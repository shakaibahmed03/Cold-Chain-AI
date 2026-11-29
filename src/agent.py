from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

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

class AgentState(TypedDict):

    # Store conversation history and append new messages
    messages: Annotated[list[BaseMessage], add_messages]


def build_agent(tools=TOOLS):
    """Build the agent with any tools: real ones for the app, fake ones for tests."""

    # Make tool definitions available to the model
    llm = ChatOpenAI(model=config.OPENAI_MODEL).bind_tools(tools)

    def reasoning_node(state: AgentState):
        # Send system instructions and conversation to the LLM
        response = llm.invoke([SYSTEM_PROMPT] + state["messages"])
        return {"messages": [response]}

    builder = StateGraph(AgentState)
    builder.add_node("reasoner", reasoning_node)               # LLM thinks
    builder.add_node("tools", ToolNode(tools))                  # runs requested tools
    builder.add_edge(START, "reasoner")                         # start with the LLM
    builder.add_conditional_edges("reasoner", tools_condition)  # tool call? -> tools, else end
    builder.add_edge("tools", "reasoner")                       # after tools, think again
    return builder.compile(checkpointer=MemorySaver())          # with conversation memory


# Real tools, so the UI works exactly as before
agent = build_agent()
