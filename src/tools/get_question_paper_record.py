from __future__ import annotations

from typing import Any, Dict, Optional

from src import logger

AGENT_DB_NAME = "agent_db"
QUESTIONS_METADATA_COLLECTION = "questions_metadata"


async def get_question_paper_record_async(record_id: str) -> Dict[str, Any]:
    """
    Async fetch (Motor). Only safe when awaited on the same FastAPI event loop.
    """
    if not (record_id or "").strip():
        return {
            "success": False,
            "message": "record_id is required",
            "errors": ["record_id is empty"],
        }

    try:
        from src.db.mongo_client import Database

        db = Database.get_async_database(AGENT_DB_NAME)
        doc = await db[QUESTIONS_METADATA_COLLECTION].find_one({"_id": record_id})

        if not doc:
            return {"success": False, "message": "Record not found", "record_id": record_id}

        return {"success": True, "record_id": record_id, "data": doc}
    except Exception as e:
        logger.error(f"get_question_paper_record_async failed: {e}")
        return {
            "success": False,
            "message": "Fetch failed (async)",
            "errors": [str(e) or "async fetch failed"],
        }


def get_question_paper_record_sync(record_id: str) -> Dict[str, Any]:
    """
    Sync fetch (PyMongo). Safe for sync tool runners (DeepAgents agent.invoke).
    """
    if not (record_id or "").strip():
        return {
            "success": False,
            "message": "record_id is required",
            "errors": ["record_id is empty"],
        }

    try:
        from src.db.mongo_client import Database

        db = Database.get_database(AGENT_DB_NAME)
        doc: Optional[Dict[str, Any]] = db[QUESTIONS_METADATA_COLLECTION].find_one(
            {"_id": record_id}
        )

        if not doc:
            return {"success": False, "message": "Record not found", "record_id": record_id}

        return {"success": True, "record_id": record_id, "data": doc}
    except Exception as e:
        logger.error(f"get_question_paper_record_sync failed: {e}")
        return {
            "success": False,
            "message": "Fetch failed (sync)",
            "errors": [str(e) or "sync fetch failed"],
        }


def get_question_paper_record(record_id: str) -> Dict[str, Any]:
    """
    Fetch a stored question paper record by record_id from MongoDB.

    Input: record_id (str)
    Output: {success: bool, data?: dict, message?: str, errors?: [str]}
    """
    return get_question_paper_record_sync(record_id)


# Ensure tool always has a description for LangChain conversion
if not (get_question_paper_record.__doc__ or "").strip():
    get_question_paper_record.__doc__ = (
        "Fetch a stored question paper record by record_id from MongoDB."
    )
