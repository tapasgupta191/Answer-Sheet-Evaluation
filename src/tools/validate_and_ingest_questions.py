# """
# Tool: validate_and_ingest_questions – validate question schema and store in database (questions_metadata collection).
# """

# import uuid
# from typing import Any, Dict, List

# from src import logger

# AGENT_DB_NAME = "agent_db"
# QUESTIONS_METADATA_COLLECTION = "questions_metadata"


# def _validate_schema(data: Dict[str, Any]) -> List[str]:
#     """Validate schema and return list of actionable error messages (empty if ok)."""
#     errors: List[str] = []
#     if not isinstance(data.get("questions"), list):
#         errors.append("'questions' must be an array of question objects. Got invalid or missing value.")
#         return errors
#     questions = data["questions"]
#     for i, q in enumerate(questions):
#         prefix = f"questions[{i}]"
#         if not isinstance(q, dict):
#             errors.append(f"{prefix}: must be an object with questionNumber, questionText, etc. Correct this item and retry.")
#             continue
#         qnum = q.get("questionNumber")
#         if qnum is None or (isinstance(qnum, str) and not qnum.strip()):
#             errors.append(f"{prefix}: missing or empty 'questionNumber'. Add a non-empty string (e.g. '1', '2a').")
#         elif not isinstance(qnum, (str, int, float)):
#             errors.append(f"{prefix}: 'questionNumber' must be a string or number. Got {type(qnum).__name__}. Fix and retry.")
#         if "questionText" in q and q["questionText"] is not None and not isinstance(q["questionText"], str):
#             errors.append(f"{prefix}: 'questionText' must be a string. Got {type(q.get('questionText')).__name__}. Fix and retry.")
#         max_marks = q.get("maxMarks")
#         if max_marks is not None and not isinstance(max_marks, (int, float)):
#             errors.append(f"{prefix}: 'maxMarks' must be a number or null. Got {type(max_marks).__name__}. Fix and retry.")
#         ev_steps = q.get("evaluationSteps")
#         if ev_steps is not None and not isinstance(ev_steps, list):
#             errors.append(f"{prefix}: 'evaluationSteps' must be an array of step objects or null. Got {type(ev_steps).__name__}. Fix and retry.")
#         elif isinstance(ev_steps, list):
#             for j, step in enumerate(ev_steps):
#                 if not isinstance(step, dict):
#                     errors.append(f"{prefix}.evaluationSteps[{j}]: must be an object with stepId, description, marks. Fix and retry.")
#     return errors


# async def validate_and_ingest_questions_impl(structured_question_metadata: Dict[str, Any]) -> Dict[str, Any]:
#     """
#     Validate the structured question schema and store it in the database.
#     On success returns questionPaperRecordId; on failure returns actionable errors.
#     """
#     errors = _validate_schema(structured_question_metadata)
#     if errors:
#         return {
#             "success": False,
#             "message": "Validation failed. Correct the payload using the errors below and call validate_and_ingest_questions again.",
#             "errors": errors,
#         }

#     try:
#         from src.db.mongo_client import Database

#         question_paper_record_id = str(uuid.uuid4())
#         payload = {k: v for k, v in structured_question_metadata.items() if k != "answerKeyOrRubricMissing"}
#         doc = {"_id": question_paper_record_id, **payload}
#         db = Database.get_async_database(AGENT_DB_NAME)
#         coll = db[QUESTIONS_METADATA_COLLECTION]
#         await coll.insert_one(doc)
#         return {
#             "success": True,
#             "message": "Stored in questions_metadata",
#             "examId": structured_question_metadata.get("examId"),
#             "questionPaperRecordId": question_paper_record_id,
#         }
#     except Exception as e:
#         err_msg = str(e)
#         logger.error(f"Ingest failed: {e}")
#         return {
#             "success": False,
#             "message": "Ingest failed. Fix the payload according to the errors below and call validate_and_ingest_questions again.",
#             "errors": [err_msg] if err_msg else ["Database insert failed. Check document shape and types (e.g. _id, nested objects) and retry."],
#         }


# def validate_and_ingest_questions(structured_question_metadata: Dict[str, Any]) -> Dict[str, Any]:
#     """
#     Validate the question schema and store it in the database (questions_metadata collection).
#     """
#     from src.utils.run_coroutine_sync import run_coroutine_sync

#     return run_coroutine_sync(validate_and_ingest_questions_impl(structured_question_metadata))

"""
Tool: validate_and_ingest_questions – validate question schema and store in database
(questions_metadata collection).

Provides:
- validate_and_ingest_questions_async: Motor (async) — use when tool runner awaits
- validate_and_ingest_questions_sync: PyMongo (sync) — use when tool runner is sync
- validate_and_ingest_questions: alias to the sync version for backwards compatibility
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List

from src import logger

AGENT_DB_NAME = "agent_db"
QUESTIONS_METADATA_COLLECTION = "questions_metadata"


def _validate_schema(data: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if not isinstance(data.get("questions"), list):
        errors.append(
            "'questions' must be an array of question objects. Got invalid or missing value."
        )
        return errors

    for i, q in enumerate(data["questions"]):
        prefix = f"questions[{i}]"
        if not isinstance(q, dict):
            errors.append(f"{prefix}: must be an object. Fix and retry.")
            continue

        qnum = q.get("questionNumber")
        if qnum is None or (isinstance(qnum, str) and not qnum.strip()):
            errors.append(f"{prefix}: missing/empty 'questionNumber'. Add e.g. '1', '2a'.")
        elif not isinstance(qnum, (str, int, float)):
            errors.append(
                f"{prefix}: 'questionNumber' must be string/number. Got {type(qnum).__name__}."
            )

        if (
            "questionText" in q
            and q["questionText"] is not None
            and not isinstance(q["questionText"], str)
        ):
            errors.append(
                f"{prefix}: 'questionText' must be a string. Got {type(q.get('questionText')).__name__}."
            )

        max_marks = q.get("maxMarks")
        if max_marks is not None and not isinstance(max_marks, (int, float)):
            errors.append(
                f"{prefix}: 'maxMarks' must be a number or null. Got {type(max_marks).__name__}."
            )

        ev_steps = q.get("evaluationSteps")
        if ev_steps is not None and not isinstance(ev_steps, list):
            errors.append(
                f"{prefix}: 'evaluationSteps' must be an array or null. Got {type(ev_steps).__name__}."
            )
        elif isinstance(ev_steps, list):
            for j, step in enumerate(ev_steps):
                if not isinstance(step, dict):
                    errors.append(
                        f"{prefix}.evaluationSteps[{j}]: must be an object (stepId/description/marks)."
                    )

    return errors


def _prepare_doc(structured_question_metadata: Dict[str, Any]) -> Dict[str, Any]:
    record_id = str(uuid.uuid4())
    payload = {
        k: v for k, v in structured_question_metadata.items() if k != "answerKeyOrRubricMissing"
    }
    return {"_id": record_id, **payload}


def _ok(structured_question_metadata: Dict[str, Any], record_id: str) -> Dict[str, Any]:
    return {
        "success": True,
        "message": "Stored in questions_metadata",
        "examId": structured_question_metadata.get("examId"),
        "questionPaperRecordId": record_id,
    }


def _fail(message: str, errors: List[str]) -> Dict[str, Any]:
    return {"success": False, "message": message, "errors": errors}


async def validate_and_ingest_questions_async(
    structured_question_metadata: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Async ingestion (Motor). Only safe when your tool runner awaits this
    in the SAME FastAPI event loop (no extra thread/loop).
    """
    errors = _validate_schema(structured_question_metadata)
    if errors:
        return _fail(
            "Validation failed. Correct the payload using the errors below and call again.",
            errors,
        )

    try:
        from src.db.mongo_client import Database

        doc = _prepare_doc(structured_question_metadata)
        record_id = doc["_id"]

        db = Database.get_async_database(AGENT_DB_NAME)
        await db[QUESTIONS_METADATA_COLLECTION].insert_one(doc)

        return _ok(structured_question_metadata, record_id)
    except Exception as e:
        logger.error(f"Ingest failed (async): {e}")
        return _fail(
            "Ingest failed (async). Check DB connectivity/config and retry.",
            [str(e) or "async insert failed"],
        )


def validate_and_ingest_questions_sync(
    structured_question_metadata: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Sync ingestion (PyMongo). Safe for sync tool runners.
    """
    errors = _validate_schema(structured_question_metadata)
    if errors:
        return _fail(
            "Validation failed. Correct the payload using the errors below and call again.",
            errors,
        )

    try:
        from src.db.mongo_client import Database

        doc = _prepare_doc(structured_question_metadata)
        record_id = doc["_id"]

        db = Database.get_database(AGENT_DB_NAME)
        db[QUESTIONS_METADATA_COLLECTION].insert_one(doc)

        return _ok(structured_question_metadata, record_id)
    except Exception as e:
        logger.error(f"Ingest failed (sync): {e}")
        return _fail(
            "Ingest failed (sync). Check DB connectivity/config and retry.",
            [str(e) or "sync insert failed"],
        )


# Backwards compatible name used by agent tools today (sync runner):
# def validate_and_ingest_questions(structured_question_metadata: Dict[str, Any]) -> Dict[str, Any]:
#     return validate_and_ingest_questions_sync(structured_question_metadata)


def validate_and_ingest_questions(structured_question_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate structured_question_metadata schema and ingest into MongoDB.

    Input: structured_question_metadata (dict)
    Output: {success: bool, message: str, questionPaperRecordId?: str, errors?: [str]}
    """
    return validate_and_ingest_questions_sync(structured_question_metadata)
