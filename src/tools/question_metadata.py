"""
Agent tools: extract_question_metadata and validate_and_ingest_questions.

Uses utils/gemini_ocr for OCR; uses merge_questions for merging paper + key.
"""

import json
import uuid
from typing import Any, Dict, List, Optional

from src import logger
from src.utils.gemini_ocr import process_pdf_with_prompt
from src.tools.merge_questions import merge_questions
AGENT_DB_NAME = "agent_db"
QUESTIONS_METADATA_COLLECTION = "questions_metadata"

_EXTRACTION_SCHEMA = """
Return JSON ONLY. No other text.

{
  "questions": [
    {
      "questionNumber": "",
      "questionText": "",
      "questionType": "",
      "answer": "",
      "maxMarks": null,
      "evaluationSteps": [
        { "stepId": null, "description": "", "marks": null }
      ]
    }
  ]
}

Rules:
- If information is missing keep fields empty.
- Do not invent data.
- Extract everything available.
- Normalize numbering (1(a) → 1a, 1(b) → 1b).
- Preserve mathematical expressions.
- questionType one of: mcq, trueFalse, shortAnswer, longAnswer, numerical, fillBlank, multiPart.
"""


def _has_complete_questions(data: Dict[str, Any]) -> bool:
    """Heuristic: answer key has enough structure to consider skipping question paper."""
    questions = data.get("questions") or []
    if not questions:
        return False
    with_text = sum(1 for q in questions if q.get("questionText"))
    with_answer = sum(1 for q in questions if q.get("answer"))
    return with_text >= 1 and with_answer >= 1 and len(questions) >= 1


async def _extract_questions_from_pdf_async(pdf_path: str) -> List[Dict[str, Any]]:
    """Extract questions list from a single PDF using Gemini OCR."""
    prompt = f"""Extract all questions and answers from this exam document (question paper or answer key).
{_EXTRACTION_SCHEMA}"""
    try:
        out = await process_pdf_with_prompt(prompt, pdf_path)
        # Try to parse JSON from response (may be wrapped in markdown)
        text = out.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            for i, line in enumerate(lines):
                if line.strip().startswith("```"):
                    text = "\n".join(lines[i + 1 :])
                    break
            if text.endswith("```"):
                text = text.rsplit("```", 1)[0]
        parsed = json.loads(text) if text else {}
        return parsed.get("questions") or []
    except Exception as e:
        logger.error(f"PDF extraction failed for {pdf_path}: {e}")
        return []


async def _extract_question_metadata_impl(
    question_paper_pdf: Optional[str] = None,
    answer_key_pdf: Optional[str] = None,
    rubric: Optional[str] = None,
    exam_details: Optional[Dict[str, Any]] = None,
    additional_context: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Tool: Extract and merge question metadata from question paper and/or answer key PDFs.

    Processes answer key first. If it contains complete information, question paper
    may be skipped; otherwise question paper is processed and results are merged.

    Inputs (all optional): question_paper_pdf path, answer_key_pdf path, rubric text,
    exam_details dict, additional_context text.

    Returns structured_question_metadata (exam-level fields + questions list).
    """
    exam_details = exam_details or {}
    questions_from_key: List[Dict[str, Any]] = []
    questions_from_paper: List[Dict[str, Any]] = []

    # 1. Process answer key first (per spec)
    if answer_key_pdf:
        questions_from_key = await _extract_questions_from_pdf_async(answer_key_pdf)
        if _has_complete_questions({"questions": questions_from_key}):
            # Answer key has complete information: skip question paper processing
            merged = questions_from_key
        else:
            if question_paper_pdf:
                questions_from_paper = await _extract_questions_from_pdf_async(question_paper_pdf)
            merged = merge_questions(questions_from_paper, questions_from_key)
    else:
        if question_paper_pdf:
            questions_from_paper = await _extract_questions_from_pdf_async(question_paper_pdf)
            merged = questions_from_paper
        else:
            merged = []

    # Ensure supportedImages on each question
    for q in merged:
        if not isinstance(q, dict):
            continue
        if "supportedImages" not in q:
            q["supportedImages"] = []

    # Build structured_question_metadata (output schema)
    rubric_text = (rubric or "").strip()
    has_any_answer = any(
        isinstance(q, dict) and (q.get("answer") or "").strip()
        for q in merged
    )
    answer_key_or_rubric_missing = not rubric_text and not has_any_answer

    structured = {
        "examId": exam_details.get("examId", ""),
        "class": exam_details.get("class", ""),
        "subject": exam_details.get("subject", ""),
        "examType": exam_details.get("examType", ""),
        "totalMarks": exam_details.get("totalMarks") or 0,
        "durationMinutes": exam_details.get("durationMinutes") or 0,
        "rubric": rubric_text,
        "additionalContext": (additional_context or "").strip(),
        "language": exam_details.get("language", "en"),
        "questions": merged,
        "answerKeyOrRubricMissing": answer_key_or_rubric_missing,
    }
    return structured


def _validate_schema(data: Dict[str, Any]) -> List[str]:
    """Validate schema and return list of actionable error messages (empty if ok)."""
    errors: List[str] = []
    if not isinstance(data.get("questions"), list):
        errors.append("'questions' must be an array of question objects. Got invalid or missing value.")
        return errors
    questions = data["questions"]
    for i, q in enumerate(questions):
        prefix = f"questions[{i}]"
        if not isinstance(q, dict):
            errors.append(f"{prefix}: must be an object with questionNumber, questionText, etc. Correct this item and retry.")
            continue
        qnum = q.get("questionNumber")
        if qnum is None or (isinstance(qnum, str) and not qnum.strip()):
            errors.append(f"{prefix}: missing or empty 'questionNumber'. Add a non-empty string (e.g. '1', '2a').")
        elif not isinstance(qnum, (str, int, float)):
            errors.append(f"{prefix}: 'questionNumber' must be a string or number. Got {type(qnum).__name__}. Fix and retry.")
        if "questionText" in q and q["questionText"] is not None and not isinstance(q["questionText"], str):
            errors.append(f"{prefix}: 'questionText' must be a string. Got {type(q.get('questionText')).__name__}. Fix and retry.")
        max_marks = q.get("maxMarks")
        if max_marks is not None and not isinstance(max_marks, (int, float)):
            errors.append(f"{prefix}: 'maxMarks' must be a number or null. Got {type(max_marks).__name__}. Fix and retry.")
        ev_steps = q.get("evaluationSteps")
        if ev_steps is not None and not isinstance(ev_steps, list):
            errors.append(f"{prefix}: 'evaluationSteps' must be an array of step objects or null. Got {type(ev_steps).__name__}. Fix and retry.")
        elif isinstance(ev_steps, list):
            for j, step in enumerate(ev_steps):
                if not isinstance(step, dict):
                    errors.append(f"{prefix}.evaluationSteps[{j}]: must be an object with stepId, description, marks. Fix and retry.")
    return errors


async def _validate_and_ingest_questions_impl(structured_question_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate the structured question schema and store it in the database.

    Performs schema validation, question numbering validation, and marks validation.
    On success, stores the document in the questions_metadata collection.

    Returns dict with success flag and message or validation errors.
    """
    errors = _validate_schema(structured_question_metadata)
    if errors:
        return {
            "success": False,
            "message": "Validation failed. Correct the payload using the errors below and call validate_and_ingest_questions again.",
            "errors": errors,
        }

    try:
        from src.db.mongo_client import Database

        question_paper_record_id = str(uuid.uuid4())
        # Exclude transient flag from stored document
        payload = {k: v for k, v in structured_question_metadata.items() if k != "answerKeyOrRubricMissing"}
        doc = {"_id": question_paper_record_id, **payload}
        db = Database.get_async_database(AGENT_DB_NAME)
        coll = db[QUESTIONS_METADATA_COLLECTION]
        await coll.insert_one(doc)
        return {
            "success": True,
            "message": "Stored in questions_metadata",
            "examId": structured_question_metadata.get("examId"),
            "questionPaperRecordId": question_paper_record_id,
        }
    except Exception as e:
        err_msg = str(e)
        logger.error(f"Ingest failed: {e}")
        return {
            "success": False,
            "message": "Ingest failed. Fix the payload according to the errors below and call validate_and_ingest_questions again.",
            "errors": [err_msg] if err_msg else ["Database insert failed. Check document shape and types (e.g. _id, nested objects) and retry."],
        }


# -----------------------------------------------------------------------------
# Sync tool wrappers for LangChain / DeepAgents (invoke is sync). Names match spec.
# -----------------------------------------------------------------------------


def extract_question_metadata(
    question_paper_pdf: Optional[str] = None,
    answer_key_pdf: Optional[str] = None,
    rubric: Optional[str] = None,
    exam_details: Optional[Dict[str, Any]] = None,
    additional_context: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Extract and merge question metadata from question paper and/or answer key PDFs.

    Process answer key first; if it has complete information, question paper may be skipped.
    Otherwise process question paper and merge. Pass file paths to the PDFs.
    """
    import asyncio
    return asyncio.run(
        _extract_question_metadata_impl(
            question_paper_pdf=question_paper_pdf,
            answer_key_pdf=answer_key_pdf,
            rubric=rubric,
            exam_details=exam_details,
            additional_context=additional_context,
        )
    )


def validate_and_ingest_questions(structured_question_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate the question schema and store it in the database (questions_metadata collection).
    """
    import asyncio
    return asyncio.run(_validate_and_ingest_questions_impl(structured_question_metadata))


# -----------------------------------------------------------------------------
# Get question paper record (for follow-up context)
# -----------------------------------------------------------------------------


async def _get_question_paper_record_impl(record_id: str) -> Dict[str, Any]:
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
        # Convert to dict and ensure _id is string for JSON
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
    Get question paper record by record_id. Use this for follow-up requests when you need
    the current stored data as context (e.g. user asks to change an answer or add rubric).
    """
    import asyncio
    return asyncio.run(_get_question_paper_record_impl(record_id))
