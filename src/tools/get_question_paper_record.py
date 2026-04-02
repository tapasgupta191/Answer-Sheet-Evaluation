from __future__ import annotations

from typing import Any, Dict

from src import logger
from src.db.mongo_client import Database

AGENT_DB_NAME = "agentDb"
QUESTIONS_METADATA_COLLECTION = "questionsMetadata"


def get_question_paper_record(record_id: str) -> Dict[str, Any]:
    """
    Fetch a stored question paper record by record_id from MongoDB.

    Input: record_id (str)
    Output: {success: bool, data?: dict, message?: str, errors?: [str]}
    """
    if not (record_id or "").strip():
        return {
            "success": False,
            "message": "record_id is required",
            "errors": ["record_id is empty"],
        }

    try:
        db = Database.get_database(AGENT_DB_NAME)
        doc = db[QUESTIONS_METADATA_COLLECTION].find_one({"_id": record_id})

        if not doc:
            return {"success": False, "message": "Record not found", "record_id": record_id}

        return {"success": True, "record_id": record_id, "data": doc}

    except Exception as e:
        logger.error(f"get_question_paper_record failed: {e}")
        return {
            "success": False,
            "message": "Fetch failed",
            "errors": [str(e) or "fetch failed"],
        }
