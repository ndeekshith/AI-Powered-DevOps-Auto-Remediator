from typing import Optional, Dict

from src.config import (
    MONGODB_URI,
    MONGODB_DB_NAME,
    MONGODB_PLAYBOOKS_COLLECTION,
)


_mongo_client = None
_playbooks_col = None


def _get_collection():
    global _mongo_client, _playbooks_col
    if _playbooks_col is not None:
        return _playbooks_col
    try:
        from pymongo import MongoClient
        _mongo_client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=1500)
        db = _mongo_client[MONGODB_DB_NAME]
        _playbooks_col = db[MONGODB_PLAYBOOKS_COLLECTION]
        _mongo_client.admin.command("ping")
        return _playbooks_col
    except Exception:
        _playbooks_col = None
        return None


def init_playbook_db() -> None:
    """Ensure MongoDB collection exists and seed defaults if empty.

    If MongoDB is not reachable, function returns without raising.
    """
    col = _get_collection()
    if col is None:

        return
    if col.estimated_document_count() == 0:
        col.insert_many(
            [
                {
                    "_id": "DISK_FULL",
                    "alert_type": "DISK_FULL",
                    "action": "cleanup_tmp_and_logs",
                    "rollback_action": "rollback_cleanup_tmp_and_logs",
                },
                {
                    "_id": "ZOMBIE_POD",
                    "alert_type": "ZOMBIE_POD",
                    "action": "restart_pod_and_log",
                    "rollback_action": "rollback_restart_pod",
                },
            ]
        )


def get_playbook(alert_type: str) -> Optional[Dict[str, Optional[str]]]:
    """Fetch a playbook for a given alert type from MongoDB if available."""
    col = _get_collection()
    if col is None:
        return None
    doc = col.find_one({"alert_type": alert_type}, {"_id": 0})
    if not doc:
        return None
    return {"action": doc.get("action"), "rollback_action": doc.get("rollback_action")}


