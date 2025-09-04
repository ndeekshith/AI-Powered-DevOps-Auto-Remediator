from typing import Optional

from src.config import SLACK_BOT_TOKEN, PAGERDUTY_ROUTING_KEY, SLACK_CHANNEL


def send_slack_notification(message: str, channel: Optional[str] = None) -> None:
    if not SLACK_BOT_TOKEN:
        print("[Slack] Skipped: SLACK_BOT_TOKEN not configured.")
        print(message)
        return
    try:
        from slack_sdk import WebClient
        client = WebClient(token=SLACK_BOT_TOKEN)
        dest = channel or SLACK_CHANNEL
        try:
            client.chat_postMessage(channel=dest, text=message)
        except Exception as e:
            print(f"[Slack] Post failed for {dest}: {e}. Ensure the bot is invited to the channel and the channel exists.")
            raise
        print(f"[Slack] Message sent to {dest}")
    except Exception as e:
        print(f"[Slack] Failed to send message: {e}")


def trigger_pagerduty_incident(title: str, details: str) -> None:
    if not PAGERDUTY_ROUTING_KEY:
        print("[PagerDuty] Skipped: routing key not configured.")
        print(f"Title: {title}\nDetails: {details}")
        return
    try:
        from pdpyras import EventsAPISession
        session = EventsAPISession(PAGERDUTY_ROUTING_KEY)
        session.trigger(
            title,
            source="auto-remediator",
            severity="error",
            custom_details={"details": details},
        )
        print("[PagerDuty] Incident triggered")
    except Exception as e:
        print(f"[PagerDuty] Failed to trigger incident: {e}")


