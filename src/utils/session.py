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


async def get_or_create_session(collection_name: str, session_id: str) -> AgentState:
    """
    Fetch session and return last execution messages.
    If session doesn't exist, create new.
    """
    collection = _get_collection(collection_name)

    doc = await collection.find_one({"_id": session_id}, {"executions": {"$slice": -1}})

    if doc:
        last_execution = doc.get("executions", [])
        if last_execution:
            return AgentState(
                session_id=session_id,
                execution_id=str(uuid.uuid4()),
                messages=last_execution[0].get("messages", []),
            )
        return AgentState(session_id=session_id)

    # Create new session
    await collection.insert_one(
        {"_id": session_id, "created_at": datetime.utcnow(), "executions": []}
    )

    return AgentState(session_id=session_id)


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

    await collection.update_one(
        {"_id": state.session_id}, {"$push": {"executions": execution_data}}
    )


async def clear_session(session_id: str, collection_name: str) -> bool:
    """
    Delete session.
    """
    collection = _get_collection(collection_name)
    result = await collection.delete_one({"_id": session_id})
    return result.deleted_count > 0
