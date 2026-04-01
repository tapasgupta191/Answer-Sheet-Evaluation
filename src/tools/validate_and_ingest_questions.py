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
    """
    Validate schema and return list of actionable error messages (empty if ok).
    This is the core validation logic shared by all entry points.
    """
    errors: List[str] = []

    if not isinstance(data.get("questions"), list):
        errors.append(
            "'questions' must be an array of question objects. Got invalid or missing value."
        )
        return errors

    questions = data["questions"]
    for i, q in enumerate(questions):
        prefix = f"questions[{i}]"

        if not isinstance(q, dict):
            errors.append(
                f"{prefix}: must be an object with questionNumber, questionText, etc. Correct this item and retry."
            )
            continue

        # Validate questionNumber
        qnum = q.get("questionNumber")
        if qnum is None or (isinstance(qnum, str) and not qnum.strip()):
            errors.append(
                f"{prefix}: missing or empty 'questionNumber'. Add a non-empty string (e.g. '1', '2a')."
            )
        elif not isinstance(qnum, (str, int, float)):
            errors.append(
                f"{prefix}: 'questionNumber' must be a string or number. Got {type(qnum).__name__}. Fix and retry."
            )

        # Validate questionText
        if (
            "questionText" in q
            and q["questionText"] is not None
            and not isinstance(q["questionText"], str)
        ):
            errors.append(
                f"{prefix}: 'questionText' must be a string. Got {type(q.get('questionText')).__name__}. Fix and retry."
            )

        # Validate maxMarks
        max_marks = q.get("maxMarks")
        if max_marks is not None and not isinstance(max_marks, (int, float)):
            errors.append(
                f"{prefix}: 'maxMarks' must be a number or null. Got {type(max_marks).__name__}. Fix and retry."
            )

        # Validate evaluationSteps
        ev_steps = q.get("evaluationSteps")
        if ev_steps is not None and not isinstance(ev_steps, list):
            errors.append(
                f"{prefix}: 'evaluationSteps' must be an array of step objects or null. Got {type(ev_steps).__name__}. Fix and retry."
            )
        elif isinstance(ev_steps, list):
            for j, step in enumerate(ev_steps):
                if not isinstance(step, dict):
                    errors.append(
                        f"{prefix}.evaluationSteps[{j}]: must be an object with stepId, description, marks. Fix and retry."
                    )

    return errors


def _prepare_doc(structured_question_metadata: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    """
    Prepare the MongoDB document by generating a record ID and filtering payload.
    Returns tuple of (record_id, document).
    """
    record_id = str(uuid.uuid4())
    payload = {
        k: v for k, v in structured_question_metadata.items() if k != "answerKeyOrRubricMissing"
    }
    doc = {"_id": record_id, **payload}
    return record_id, doc


def _ok_response(structured_question_metadata: Dict[str, Any], record_id: str) -> Dict[str, Any]:
    """Build success response."""
    return {
        "success": True,
        "message": "Stored in questions_metadata",
        "examId": structured_question_metadata.get("examId"),
        "questionPaperRecordId": record_id,
    }


def _fail_response(message: str, errors: List[str]) -> Dict[str, Any]:
    """Build failure response."""
    return {
        "success": False,
        "message": message,
        "errors": errors,
    }


async def validate_and_ingest_questions_async(
    structured_question_metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Async version: validate question schema and ingest into MongoDB using Motor.
    Only safe when your tool runner awaits this in the SAME FastAPI event loop
    (no extra thread/loop).

    Input: structured_question_metadata (dict)
    Output: {success: bool, message: str, questionPaperRecordId?: str, errors?: [str]}
    """
    # Validate schema first
    errors = _validate_schema(structured_question_metadata)
    if errors:
        return _fail_response(
            "Validation failed. Correct the payload using the errors below and call validate_and_ingest_questions again.",
            errors,
        )

    try:
        from src.db.mongo_client import Database

        # Prepare document and record ID
        record_id, doc = _prepare_doc(structured_question_metadata)

        # Insert into database (async)
        db = Database.get_async_database(AGENT_DB_NAME)
        coll = db[QUESTIONS_METADATA_COLLECTION]
        await coll.insert_one(doc)

        return _ok_response(structured_question_metadata, record_id)

    except Exception as e:
        err_msg = str(e)
        logger.error(f"Ingest failed (async): {e}")
        return _fail_response(
            "Ingest failed. Fix the payload according to the errors below and call validate_and_ingest_questions again.",
            [err_msg]
            if err_msg
            else [
                "Database insert failed. Check document shape and types (e.g. _id, nested objects) and retry."
            ],
        )


def validate_and_ingest_questions_sync(
    structured_question_metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Sync version: validate question schema and ingest into MongoDB using PyMongo.
    Safe for sync tool runners.

    Input: structured_question_metadata (dict)
    Output: {success: bool, message: str, questionPaperRecordId?: str, errors?: [str]}
    """
    # Validate schema first
    errors = _validate_schema(structured_question_metadata)
    if errors:
        return _fail_response(
            "Validation failed. Correct the payload using the errors below and call validate_and_ingest_questions again.",
            errors,
        )

    try:
        from src.db.mongo_client import Database

        # Prepare document and record ID
        record_id, doc = _prepare_doc(structured_question_metadata)

        # Insert into database (sync)
        db = Database.get_database(AGENT_DB_NAME)
        coll = db[QUESTIONS_METADATA_COLLECTION]
        coll.insert_one(doc)

        return _ok_response(structured_question_metadata, record_id)

    except Exception as e:
        err_msg = str(e)
        logger.error(f"Ingest failed (sync): {e}")
        return _fail_response(
            "Ingest failed. Fix the payload according to the errors below and call validate_and_ingest_questions again.",
            [err_msg]
            if err_msg
            else [
                "Database insert failed. Check document shape and types (e.g. _id, nested objects) and retry."
            ],
        )


def validate_and_ingest_questions(
    structured_question_metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Main entry point (backwards compatible): validate question schema and store
    in the database (questions_metadata collection).

    This is a wrapper around the sync version for backwards compatibility with
    existing code that calls this function.

    Input: structured_question_metadata (dict)
    Output: {success: bool, message: str, questionPaperRecordId?: str, errors?: [str]}
    """
    return validate_and_ingest_questions_sync(structured_question_metadata)
