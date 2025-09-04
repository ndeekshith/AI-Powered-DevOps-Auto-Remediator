# AI‑Powered DevOps Auto‑Remediator

An event-driven remediation agent that triages infrastructure alerts, selects a playbook, executes a fix, and produces a human‑readable incident report with optional Slack and PagerDuty notifications. Built with LangGraph.

---

## Table of Contents
- [What this is](#what-this-is)
- [Architecture](#architecture)
  - [High-level flow](#high-level-flow)
  - [Execution paths](#execution-paths)
  - [State model](#state-model)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Environment variables](#environment-variables)
  - [Quick start (local)](#quick-start-local)
- [Docker](#docker)
  - [Build](#build)
  - [Run demos](#run-demos)
  - [Run with an alert file](#run-with-an-alert-file)
- [Integrations](#integrations)
  - [Slack](#slack)
  - [PagerDuty](#pagerduty)
  - [MongoDB](#mongodb)
- [Extending the Agent](#extending-the-agent)
  - [Add a new remediation tool](#add-a-new-remediation-tool)
  - [Add a rollback](#add-a-rollback)
  - [Add a new playbook](#add-a-new-playbook)
- [Operations](#operations)
  - [Configuration tips](#configuration-tips)
  - [Troubleshooting](#troubleshooting)
  - [Security and secrets](#security-and-secrets)
- [Code Map](#code-map)

---

## What this is
This project demonstrates a practical auto‑remediation loop:
1. Ingest an alert payload
2. Triage/classify with an LLM (Google Gemini)
3. Lookup the remediation playbook
4. Execute the tool (script/action) against the target
5. Produce a report, and optionally notify Slack/PagerDuty
6. Escalate to a human when confidence is low or execution fails

The agent is orchestrated with LangGraph; nodes are regular Python functions with a shared state.

---

## Architecture

### High-level flow
```mermaid
flowchart LR
  A[raw_alert] --> B[triage_alert]
  B --> C[lookup_playbook]
  C --> D[execute_fix]
  D -->|success| E[log_and_report]
  D -->|failure| F[escalate_to_human]
```

### Execution paths
```mermaid
sequenceDiagram
  participant S as System
  participant Agent as Remediator
  participant Slack as Slack (optional)
  participant PD as PagerDuty (optional)

  S->>Agent: alert payload
  Agent->>Agent: triage_alert (Gemini)
  Agent->>Agent: lookup_playbook (Mongo fallback->memory)
  Agent->>Agent: execute_fix (tool)
  alt success
    Agent->>Agent: log_and_report
    Agent-->>Slack: post report (optional)
  else failure or low confidence
    Agent->>Agent: escalate_to_human
    Agent-->>Slack: post escalation (optional)
    Agent-->>PD: trigger incident (optional)
  end
```

### State model
The shared state is a `TypedDict` defined in `src/state.py`.

```python
class RemediationState(TypedDict):
    raw_alert: dict
    alert_type: str
    playbook_action: str
    execution_status: str
    confidence_score: float
    incident_report: str
    error_message: Optional[str]
```

---

## Getting Started

### Prerequisites
- Python 3.12+
- Google Gemini API key (required): `GOOGLE_API_KEY`
- Optional integrations:
  - Slack bot token (xoxb‑) and a channel
  - PagerDuty Events v2 routing (integration) key
  - MongoDB (local Docker or managed cluster)

### Installation
```bash
pip install -r requirements.txt
```

### Environment variables
| Key | Required | Default | Purpose |
|---|---|---|---|
| `GOOGLE_API_KEY` | Yes | — | LLM for triage/classification |
| `SLACK_BOT_TOKEN` | No | — | Post reports to Slack |
| `SLACK_CHANNEL` | No | `#alerts` | Slack channel name or ID (ID recommended) |
| `PAGERDUTY_ROUTING_KEY` | No | — | PagerDuty Events v2 integration key |
| `MONGODB_URI` | No | `mongodb://localhost:27017` | Mongo connection |
| `MONGODB_DB_NAME` | No | `auto_remediator` | Mongo database name |
| `MONGODB_PLAYBOOKS_COLLECTION` | No | `playbooks` | Mongo collection name |

Create a `.env` file (optional):
```env
GOOGLE_API_KEY=your_google_api_key
SLACK_BOT_TOKEN=xoxb-...
SLACK_CHANNEL=C01234567
PAGERDUTY_ROUTING_KEY=...
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB_NAME=auto_remediator
MONGODB_PLAYBOOKS_COLLECTION=playbooks
```

### Quick start (local)
- Run the built‑in demo scenarios:
```bash
python3 main.py
```
- Process a real alert from JSON:
```bash
python3 main.py /path/to/alert.json
```
Alert example:
```json
{
  "source": "prometheus",
  "details": "High disk usage detected on /data",
  "target": "server-db-01"
}
```

---

## Docker

### Build
```bash
docker build -t auto-remediator:latest .
```

### Run demos
```bash
docker run --rm --env-file .env auto-remediator:latest
```

### Run with an alert file
```bash
docker run --rm \
  --env-file .env \
  -v "$PWD:/app" \
  auto-remediator:latest python main.py /app/alert.json
```

Notes:
- Set `GOOGLE_API_KEY` via `--env-file .env` or `-e GOOGLE_API_KEY=...`.
- The container writes its default local DB to `/app/data`.

---

## Integrations

### Slack
1. Create an app at `https://api.slack.com/apps` → From scratch.
2. OAuth & Permissions → Scopes → add `chat:write` (and optionally `channels:read`, `chat:write.public`).
3. Install to workspace and copy the Bot User OAuth token (`xoxb-...`).
4. Invite the bot to your channel: `/invite @YourAppName`.
5. Set `SLACK_BOT_TOKEN` and `SLACK_CHANNEL` (use channel ID for reliability).

Common errors:
- `invalid_auth`: wrong token or not a bot token.
- `channel_not_found`: channel doesn’t exist or bot is not invited.

### PagerDuty
1. In PagerDuty: Services → select a service → Integrations.
2. Add Integration → Events API v2.
3. Copy the Integration Key and set it as `PAGERDUTY_ROUTING_KEY`.

### MongoDB
- The agent prefers Mongo for playbooks, but will fall back to an in‑memory dict when Mongo is unreachable.
- Seed defaults with `mongosh` (optional):
```bash
mongosh --eval '
use auto_remediator;
db.playbooks.createIndex({alert_type:1},{unique:true});
db.playbooks.insertMany([
  {alert_type:"DISK_FULL", action:"cleanup_tmp_and_logs", rollback_action:"rollback_cleanup_tmp_and_logs"},
  {alert_type:"ZOMBIE_POD", action:"restart_pod_and_log", rollback_action:"rollback_restart_pod"}
]);
'
```

---

## Extending the Agent

### Add a new remediation tool
1. Implement the tool in `src/tools.py`:
```python
def fix_things(target: str) -> str:
    print(f"Fixing things on {target}")
    return "success"

available_tools["fix_things"] = fix_things
```
2. Reference it from a playbook (Mongo or in‑memory fallback).

### Add a rollback
```python
def rollback_fix_things(target: str) -> str:
    print(f"Rolling back things on {target}")
    return "success"

rollback_tools["rollback_fix_things"] = rollback_fix_things
```
Add `rollback_action` in the playbook record.

### Add a new playbook
- Mongo (preferred): insert `{ alert_type, action, rollback_action? }` into the `playbooks` collection.
- Fallback: update the `remediation_playbooks` dict in `src/nodes.py`.

---

## Operations

### Configuration tips
- Prefer Slack channel IDs (e.g., `C01234567`) over names (`#alerts`).
- If Mongo is unavailable, the agent automatically uses in‑memory playbooks.
- PagerDuty incidents are only triggered during escalation paths.

### Troubleshooting
- `GOOGLE_API_KEY environment variable not set.` → provide `GOOGLE_API_KEY`.
- Slack `channel_not_found` → invite the bot to the channel and/or use a channel ID.
- `pdpyras` deprecation warning → safe to ignore; can migrate to `pagerduty` later.
- No playbook found → ensure Mongo record exists or add an entry to the in‑memory fallback.

### Security and secrets
- Do not commit `.env` or secrets. This repo’s `.gitignore` excludes them.
- Use a secret manager in production (AWS Secrets Manager, GCP Secret Manager, Vault, etc.).
- Rotate Slack tokens and PagerDuty routing keys periodically.

---

## Code Map
- `main.py`: entrypoint and CLI
- `src/agent.py`: builds and compiles the LangGraph
- `src/nodes.py`: node functions (triage, lookup, execute, report, escalate)
- `src/tools.py`: remediation tools and rollbacks + maps (`available_tools`, `rollback_tools`)
- `src/playbook_store.py`: Mongo playbook store with safe fallbacks
- `src/notifications.py`: Slack/PagerDuty adapters
- `src/config.py`: configuration surface (env)
- `src/state.py`: `TypedDict` state definition

---

Happy automating! 🛠️🤖
