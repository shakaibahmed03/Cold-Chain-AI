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

# Make tool definitions available to the model
llm = ChatOpenAI(
    model=config.OPENAI_MODEL
).bind_tools(TOOLS)


class AgentState(TypedDict):

    # Store conversation history and append new messages
    messages: Annotated[list[BaseMessage], add_messages]


def reasoning_node(state: AgentState):

    # Send system instructions and conversation to the LLM
    response = llm.invoke(
        [SYSTEM_PROMPT] + state["messages"]
    )

    # Return the new message to update the state
    return {"messages": [response]}

# Create a graph using our state structure
builder = StateGraph(AgentState)

# Register the reasoning node
builder.add_node("reasoner", reasoning_node)

# Register the node that executes tools
builder.add_node("tools", ToolNode(TOOLS))

# Start with the LLM
builder.add_edge(START, "reasoner")

# Tool requested? Go to tools. Otherwise, finish.
builder.add_conditional_edges("reasoner", tools_condition)

# After tool execution, return results to the LLM
builder.add_edge("tools", "reasoner")

# Compile the graph with conversation memory
agent = builder.compile(checkpointer=MemorySaver())
