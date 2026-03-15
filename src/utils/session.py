from dataclasses import dataclass, field
from typing import Dict, List
import uuid
from datetime import datetime

from src.db.mongo_client import Database

AGENT_DB_NAME = "agent_db"


def _get_collection(collection_name: str):
    """Get MongoDB collection."""
    db = Database.get_async_database(AGENT_DB_NAME)
    return db[collection_name]


@dataclass
class AgentState:
    """Session state container."""

    session_id: str
    execution_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    messages: List[Dict[str, str]] = field(default_factory=list)
    user_id: str | None = None


async def get_or_create_session(
    collection_name: str, session_id: str, user_id: str | None = None
) -> AgentState:
    """
    Fetch session and return last execution messages.
    If session doesn't exist, create new. user_id is stored on the session and used by the agent.
    """
    collection = _get_collection(collection_name)

    doc = await collection.find_one(
        {"_id": session_id},
        {"executions": {"$slice": -1}, "user_id": 1},
    )

    if doc:
        last_execution = doc.get("executions", [])
        stored_user_id = user_id if user_id is not None else doc.get("user_id")
        if last_execution:
            return AgentState(
                session_id=session_id,
                execution_id=str(uuid.uuid4()),
                messages=last_execution[0].get("messages", []),
                user_id=stored_user_id,
            )
        return AgentState(session_id=session_id, user_id=stored_user_id)

    # Create new session
    now = datetime.utcnow()
    await collection.insert_one(
        {
            "_id": session_id,
            "created_at": now,
            "last_activity": now,
            "executions": [],
            **({"user_id": user_id} if user_id is not None else {}),
        }
    )

    return AgentState(session_id=session_id, user_id=user_id)


async def save_execution(state: AgentState, collection_name: str) -> None:
    """
    Save new execution.
    """
    collection = _get_collection(collection_name)

    execution_data = {
        "execution_id": state.execution_id,
        "messages": state.messages,
        "created_at": datetime.utcnow(),
    }

    update: Dict = {
        "$push": {"executions": execution_data},
        "$set": {"last_activity": datetime.utcnow()},
    }
    if state.user_id is not None:
        update["$set"]["user_id"] = state.user_id

    await collection.update_one({"_id": state.session_id}, update)


async def clear_session(session_id: str, collection_name: str) -> bool:
    """
    Delete session.
    """
    collection = _get_collection(collection_name)
    result = await collection.delete_one({"_id": session_id})
    return result.deleted_count > 0


async def get_last_sessions(
    collection_name: str,
    limit: int = 1,
    exclude_session_id: str | None = None,
) -> List[Dict]:
    """
    Fetch the latest N sessions (by most recent activity) for agent context.
    exclude_session_id: if set, skip this session so we don't duplicate current session.
    Returns list of session docs with recent execution messages.
    """
    collection = _get_collection(collection_name)
    query = {}
    if exclude_session_id:
        query["_id"] = {"$ne": exclude_session_id}
    cursor = collection.find(
        query,
        {"_id": 1, "executions": {"$slice": -1}, "last_activity": 1, "user_id": 1},
    ).sort("last_activity", -1).limit(limit)
    docs = await cursor.to_list(length=limit)
    return docs
