"""
Tool: get_question_paper_record – fetch a question paper record by record_id for follow-up context.
"""

from typing import Any, Dict

from src import logger

AGENT_DB_NAME = "agent_db"
QUESTIONS_METADATA_COLLECTION = "questions_metadata"


async def get_question_paper_record_impl(record_id: str) -> Dict[str, Any]:
    """
    Fetch a question paper record by record_id (_id) for follow-up context.
    Returns the full document or error.
    """
    if not (record_id or "").strip():
        return {"success": False, "message": "record_id is required", "errors": ["record_id cannot be empty"]}
    try:
        from src.db.mongo_client import Database

        db = Database.get_async_database(AGENT_DB_NAME)
        coll = db[QUESTIONS_METADATA_COLLECTION]
        doc = await coll.find_one({"_id": record_id.strip()})
        if doc is None:
            return {
                "success": False,
                "message": "Record not found",
                "errors": [f"No question paper record found for record_id: {record_id}"],
            }
        out = dict(doc)
        if "_id" in out:
            out["_id"] = str(out["_id"])
        return {"success": True, "data": out}
    except Exception as e:
        logger.error(f"get_question_paper_record failed: {e}")
        return {
            "success": False,
            "message": str(e),
            "errors": [str(e)],
        }


def get_question_paper_record(record_id: str) -> Dict[str, Any]:
    """
    Get question paper record by record_id. Use for follow-up requests when you need
    the current stored data as context (e.g. user asks to change an answer or add rubric).
    """
    from src.utils.run_coroutine_sync import run_coroutine_sync

    return run_coroutine_sync(get_question_paper_record_impl(record_id))
