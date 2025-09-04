from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field
from typing import Literal

from src.state import RemediationState
from src.tools import available_tools, rollback_tools
from src.config import GOOGLE_API_KEY, CONFIDENCE_THRESHOLD
from src.playbook_store import get_playbook
from src.notifications import send_slack_notification, trigger_pagerduty_incident

# --- Triage Node with Gemini ---

# 1. Define the structured output for the LLM
class Triage(BaseModel):
    """A structured representation of a triaged infrastructure alert."""
    alert_type: Literal["DISK_FULL", "ZOMBIE_POD", "UNKNOWN"] = Field(
        description="The classified type of the alert."
    )
    confidence: float = Field(
        description="The confidence score of the classification, from 0.0 to 1.0."
    )

# 2. Create the triage_alert node function
def triage_alert(state: RemediationState) -> dict:
    """
    Triage the incoming alert using Google Gemini with structured output.
    """
    print("---NODE: Triage Alert---")

    if not GOOGLE_API_KEY:
        raise ValueError("GOOGLE_API_KEY environment variable not set.")

    # Initialize the Gemini model with structured output capabilities
    llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=GOOGLE_API_KEY)
    structured_llm = llm.with_structured_output(Triage)

    prompt = f"""
    You are an expert DevOps Site Reliability Engineer (SRE). Your job is to analyze the following monitoring alert, classify it into a known `alert_type`, and provide a confidence score.

    The alert must be classified into one of the following types: DISK_FULL, ZOMBIE_POD, UNKNOWN.

    Alert Details:
    {state['raw_alert']}
    """

    response = structured_llm.invoke(prompt)

    print(f" Triage Result: Classified as '{response.alert_type}' with {response.confidence:.2f} confidence.")
    return {
        "alert_type": response.alert_type,
        "confidence_score": response.confidence,
    }


# --- Other Nodes ---

remediation_playbooks = {
    "DISK_FULL": {"action": "cleanup_tmp_and_logs"},
    "ZOMBIE_POD": {"action": "restart_pod_and_log"},
}

def lookup_playbook(state: RemediationState) -> dict:
    """Looks up the playbook for the given alert type."""
    print("---NODE: Lookup Playbook---")
    alert_type = state['alert_type']
    # Prefer DB-backed playbooks; fallback to in-memory defaults
    action_info = get_playbook(alert_type) or remediation_playbooks.get(alert_type)

    if action_info:
        action = action_info['action']
        print(f" Playbook Found: Action '{action}' for alert '{alert_type}'.")
        return {"playbook_action": action}
    else:
        print(f" Playbook Error: No action found for alert '{alert_type}'.")
        return {"playbook_action": None, "error_message": f"Playbook not found for '{alert_type}'"}

def execute_fix(state: RemediationState) -> dict:
    """Executes the remediation action using a predefined tool."""
    print("---NODE: Execute Fix---")
    action_to_run = state['playbook_action']
    tool = available_tools.get(action_to_run)

    if not tool:
        error_msg = f"Tool '{action_to_run}' not found."
        print(f" Executor Error: {error_msg}")
        return {"execution_status": "failure", "error_message": error_msg}

    # Extract target from the alert, default if not present
    target = state['raw_alert'].get('target', 'unknown_target')

    try:
        result = tool(target)
        print(f" Executor Success: Action completed with status: {result}")
        return {"execution_status": result}
    except Exception as e:
        error_msg = f"Action failed with error: {e}"
        print(f" Executor Failure: {error_msg}")
        # Attempt rollback if available in DB
        alert_type = state.get('alert_type')
        pb = get_playbook(alert_type) if alert_type else None
        rollback_action = pb.get('rollback_action') if pb else None
        if rollback_action:
            rollback_fn = rollback_tools.get(rollback_action)
            if rollback_fn:
                try:
                    print(f" Attempting rollback via '{rollback_action}'...")
                    rollback_fn(target)
                    print(" Rollback completed.")
                except Exception as re:
                    print(f" Rollback failed: {re}")
        return {"execution_status": "failure", "error_message": error_msg}

def log_and_report(state: RemediationState) -> dict:
    """Creates a final summary report for a successful remediation."""
    print("---NODE: Log and Report---")
    report = (
        f" Incident Resolved\n"
        f"  - Alert Type: {state['alert_type']}\n"
        f"  - Action Taken: {state['playbook_action']}\n"
        f"  - Status: {state['execution_status']}"
    )
    print(f" Report:\n{report}")
    send_slack_notification(report)
    return {"incident_report": report}

def escalate_to_human(state: RemediationState) -> dict:
    """Generates an escalation report when automation fails."""
    print("---NODE: Escalate to Human---")
    error_message = state.get('error_message', 'No specific error message.')
    if state['confidence_score'] < CONFIDENCE_THRESHOLD:
        error_message = f"Low confidence score ({state['confidence_score']:.2f}) from Triage Agent."

    report = (
        f" ESCALATION REQUIRED\n"
        f"  - Alert Type: {state.get('alert_type', 'N/A')}\n"
        f"  - Reason: {error_message}\n"
        f"  - Raw Alert: {state['raw_alert']}"
    )
    print(f" Escalation Report:\n{report}")
    send_slack_notification(report)
    trigger_pagerduty_incident("Auto-Remediator Escalation", report)
    return {"incident_report": report}