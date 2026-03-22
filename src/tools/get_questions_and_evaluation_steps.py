"""
Tool: get_questions_and_evaluation_steps – load questions (with evaluationSteps) by question paper id.
"""

from typing import Any, Dict, List

from src import logger
from src.utils.run_coroutine_sync import run_coroutine_sync

AGENT_DB_NAME = "agent_db"
QUESTIONS_METADATA_COLLECTION = "questions_metadata"


async def get_questions_and_evaluation_steps_impl(question_paper_id: str) -> Dict[str, Any]:
    qid = (question_paper_id or "").strip()
    if not qid:
        return {
            "success": False,
            "message": "question_paper_id is required",
            "errors": ["question_paper_id cannot be empty"],
        }
    try:
        from src.db.mongo_client import Database

        db = Database.get_async_database(AGENT_DB_NAME)
        coll = db[QUESTIONS_METADATA_COLLECTION]
        doc = await coll.find_one({"_id": qid})
        if doc is None:
            return {
                "success": False,
                "message": "Question paper not found",
                "errors": [f"No question paper for id: {qid}"],
            }
        questions: List[Dict[str, Any]] = doc.get("questions") or []
        if not isinstance(questions, list):
            questions = []
        out_id = str(doc.get("_id", qid))
        return {
            "success": True,
            "message": "Loaded questions and evaluation steps",
            "questionPaperId": out_id,
            "questions": questions,
        }
    except Exception as e:
        logger.error(f"get_questions_and_evaluation_steps failed: {e}")
        return {
            "success": False,
            "message": str(e),
            "errors": [str(e)],
        }


def get_questions_and_evaluation_steps(question_paper_id: str) -> Dict[str, Any]:
    """Fetch questions array (with evaluationSteps, model answer, maxMarks) for a question paper."""
    return run_coroutine_sync(get_questions_and_evaluation_steps_impl(question_paper_id))
