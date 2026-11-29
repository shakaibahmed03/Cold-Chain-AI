from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from psycopg_pool import ConnectionPool

from src import config
from src.tools import (
    query_telemetry_db,
    fetch_corridor_conditions,
    search_compliance_sop
)

# Collect our three tools
TOOLS = [
    query_telemetry_db,
    fetch_corridor_conditions,
    search_compliance_sop
]

# Read the system prompt from the prompts folder
SYSTEM_PROMPT = SystemMessage(
    (Path(__file__).parent / "prompts" /
     "system_prompt.txt").read_text()
)

# How many recent user questions (with their tool calls and answers) the model sees
MAX_TURNS = 5

class AgentState(TypedDict):

    # Store conversation history and append new messages
    messages: Annotated[list[BaseMessage], add_messages]


# Save chats in Postgres so they survive restarts.
# A pool reuses open connections; LangGraph needs autocommit and no prepared statements.
def postgres_checkpointer() -> PostgresSaver:
    pool = ConnectionPool(config.POSTGRES_URL, kwargs={"autocommit": True, "prepare_threshold": 0})
    saver = PostgresSaver(pool)
    saver.setup()  # creates LangGraph's tables the first time; safe to run again
    return saver


def build_agent(tools=TOOLS, checkpointer=None):
    """Build the agent. App: real tools + Postgres memory. Tests: fake tools + in-memory storage."""

    # Main model: give up after 30s (default is 10 min); retry twice with growing waits on errors
    llm = ChatOpenAI(model=config.OPENAI_MODEL, timeout=30, max_retries=2).bind_tools(tools)

    # If the main model still fails, switch to the backup model (only if one is set in .env)
    if config.FALLBACK_MODEL:
        backup = ChatOpenAI(
            model=config.FALLBACK_MODEL,
            base_url=config.FALLBACK_BASE_URL,  # points the OpenAI client at Groq instead
            api_key=config.FALLBACK_API_KEY,
            timeout=30,
            max_retries=2,
        ).bind_tools(tools)
        llm = llm.with_fallbacks([backup])

    def reasoning_node(state: AgentState):
        # Send only the last MAX_TURNS questions; cutting at a question never splits a tool call from its result
        msgs = state["messages"]
        starts = [i for i, m in enumerate(msgs) if m.type == "human"]
        recent = msgs[starts[-MAX_TURNS]:] if len(starts) > MAX_TURNS else msgs
        response = llm.invoke([SYSTEM_PROMPT] + recent)
        return {"messages": [response]}

    builder = StateGraph(AgentState)
    builder.add_node("reasoner", reasoning_node)               # LLM thinks
    builder.add_node("tools", ToolNode(tools))                  # runs requested tools
    builder.add_edge(START, "reasoner")                         # start with the LLM
    builder.add_conditional_edges("reasoner", tools_condition)  # tool call? -> tools, else end
    builder.add_edge("tools", "reasoner")                       # after tools, think again
    # Stop runaway loops at 15 steps (~7 tool rounds); LangGraph's default is 10,007
    return builder.compile(checkpointer=checkpointer or postgres_checkpointer()).with_config(recursion_limit=15)
