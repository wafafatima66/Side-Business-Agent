"""The orchestrator: a LangGraph graph that routes a request to the right agent, then to quality checks.

    START -> (router) -> instagram | blog | video | analytics | strategy -> judge -> END
"""
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .agents import AGENTS


class AgentState(TypedDict, total=False):
    business: str
    agent: str
    context: dict  # extra inputs, e.g. recent styles
    result: dict[str, Any]


def _agent_node(fn):
    def node(state: AgentState) -> AgentState:
        return {"result": fn(state["business"], **state.get("context", {}))}

    return node


def judge(state: AgentState) -> AgentState:
    """Phase 3: an LLM judge scores each draft (SEO, brand voice, accuracy) before it reaches the queue."""
    return {}


def route(state: AgentState) -> str:
    return state["agent"]


builder = StateGraph(AgentState)
for name, fn in AGENTS.items():
    builder.add_node(name, _agent_node(fn))
    builder.add_edge(name, "judge")
builder.add_node("judge", judge)
builder.add_conditional_edges(START, route, {name: name for name in AGENTS})
builder.add_edge("judge", END)

graph = builder.compile()
