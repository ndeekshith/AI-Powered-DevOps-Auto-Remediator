import os
from dotenv import load_dotenv

load_dotenv()

# Google API Key
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

# Notification config
SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
PAGERDUTY_ROUTING_KEY = os.getenv("PAGERDUTY_ROUTING_KEY")
SLACK_CHANNEL = os.getenv("SLACK_CHANNEL", "#alerts")

# Agent configuration
CONFIDENCE_THRESHOLD = 0.90

# Playbook DB configuration
PLAYBOOK_DB_PATH = os.getenv("PLAYBOOK_DB_PATH", os.path.join(os.getcwd(), "data/playbooks.db"))

# MongoDB configuration (preferred)
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "auto_remediator")
MONGODB_PLAYBOOKS_COLLECTION = os.getenv("MONGODB_PLAYBOOKS_COLLECTION", "playbooks")