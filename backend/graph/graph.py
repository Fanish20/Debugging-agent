from langgraph.graph import StateGraph, END
from graph.state import AgentState
from graph.nodes import planner_node, analyzer_node, fixer_node, verifier_node, should_retry

def build_graph():
    workflow = StateGraph(AgentState)

    # Register nodes
    workflow.add_node("planner",  planner_node)
    workflow.add_node("analyzer", analyzer_node)
    workflow.add_node("fixer",    fixer_node)
    workflow.add_node("verifier", verifier_node)

    # Linear flow
    workflow.set_entry_point("planner")
    workflow.add_edge("planner",  "analyzer")
    workflow.add_edge("analyzer", "fixer")
    workflow.add_edge("fixer",    "verifier")

    # Verifier → retry loop or end
    workflow.add_conditional_edges(
        "verifier",
        should_retry,
        {
            "retry": "fixer",
            "done":  END,
        },
    )

    return workflow.compile()


# Singleton — import this everywhere
graph = build_graph()