import json
import sys

from src.agent import create_remediator_graph

def run_agent():
    """Run the auto-remediator.

    Usage:
      - With no args: runs the two built-in demo scenarios.
      - With one arg: a path to a JSON file containing an alert payload to process.
    """
    app = create_remediator_graph()

    if len(sys.argv) == 2:
        with open(sys.argv[1], "r") as f:
            alert = json.load(f)
        final = app.invoke({"raw_alert": alert})
        print(json.dumps(final, indent=2))
        return

    # Demo mode
    print("\n--- Running Test Case 1: Successful DISK_FULL Remediation ---")
    mock_alert_success = {
        "source": "prometheus",
        "details": "Alert: High disk usage detected on volume '/data'. Current usage is 95%.",
        "target": "server-db-01"
    }
    final_state_success = app.invoke({"raw_alert": mock_alert_success})
    print("\n--- Final Incident Report (Success) ---")
    print(final_state_success['incident_report'])

    print("\n" + "="*50 + "\n")

    print("--- Running Test Case 2: Escalation for UNKNOWN Alert ---")
    mock_alert_unknown = {
        "source": "datadog",
        "details": "Network latency spike between service-auth and service-billing.",
        "target": "vpc-main"
    }
    final_state_unknown = app.invoke({"raw_alert": mock_alert_unknown})
    print("\n--- Final Incident Report (Escalation) ---")
    print(final_state_unknown['incident_report'])


if __name__ == "__main__":
    run_agent()