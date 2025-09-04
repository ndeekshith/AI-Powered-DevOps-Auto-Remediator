from typing import Dict

from langgraph.graph import StateGraph, END

from src.state import RemediationState
from src.nodes import (
    triage_alert,
    lookup_playbook,
    execute_fix,
    log_and_report,
    escalate_to_human,
)
from src.config import CONFIDENCE_THRESHOLD
from src.playbook_store import init_playbook_db


def _decide_next_step(state: RemediationState) -> str:
    """Route after execution based on confidence and execution status."""
    if state.get("confidence_score", 0.0) < CONFIDENCE_THRESHOLD:
        return "escalate_to_human"
    if state.get("execution_status") == "success":
        return "log_and_report"
    return "escalate_to_human"


def create_remediator_graph():
    """Build and compile the remediation graph."""
    # Ensure the playbook DB exists before running any flows
    init_playbook_db()
    graph = StateGraph(RemediationState)

    graph.add_node("triage_alert", triage_alert)
    graph.add_node("lookup_playbook", lookup_playbook)
    graph.add_node("execute_fix", execute_fix)
    graph.add_node("log_and_report", log_and_report)
    graph.add_node("escalate_to_human", escalate_to_human)

    graph.set_entry_point("triage_alert")
    graph.add_edge("triage_alert", "lookup_playbook")
    graph.add_edge("lookup_playbook", "execute_fix")

    graph.add_conditional_edges(
        "execute_fix",
        _decide_next_step,
        {
            "log_and_report": "log_and_report",
            "escalate_to_human": "escalate_to_human",
        },
    )

    graph.add_edge("log_and_report", END)
    graph.add_edge("escalate_to_human", END)

    return graph.compile()