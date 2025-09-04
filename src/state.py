from typing import TypedDict, List, Optional

class RemediationState(TypedDict):
    """
    Defines the state that is passed between nodes in the graph
    """
    raw_alert : dict

    alert_type : str

    playbook_action : str

    execution_status : str

    confidence_score : float

    incident_report : str

    error_message : Optional[str]