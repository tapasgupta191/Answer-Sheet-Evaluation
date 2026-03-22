"""
Tool: do_evaluation – score student answers, merge question fields, persist to answer_papers.
"""

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from src import Settings, logger
from src.tools.merge_questions import _normalize_qnum
from src.utils.run_coroutine_sync import run_coroutine_sync

AGENT_DB_NAME = "agent_db"
ANSWER_PAPERS_COLLECTION = "answer_papers"


def _student_answer_map(structured_answer_data: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    raw = (structured_answer_data or {}).get("answer") or []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        k = _normalize_qnum(item.get("questionNumber"))
        if not k:
            continue
        text = item.get("studentAnswer")
        out[k] = (text or "").strip() if isinstance(text, str) else str(text or "").strip()
    return out


def _build_question_row(
    q: Dict[str, Any],
    student_answer: str,
    allotted: float,
    justification: str,
) -> Dict[str, Any]:
    row = {
        "questionNumber": str(q.get("questionNumber", "")).strip(),
        "questionText": q.get("questionText") if isinstance(q.get("questionText"), str) else "",
        "questionType": q.get("questionType") if isinstance(q.get("questionType"), str) else "",
        "answer": q.get("answer") if isinstance(q.get("answer"), str) else "",
        "maxMarks": q.get("maxMarks"),
        "evaluationSteps": q.get("evaluationSteps"),
        "supportedImages": q.get("supportedImages") if isinstance(q.get("supportedImages"), list) else [],
        "studentAnswer": student_answer,
        "allottedMarks": allotted,
        "justification": justification,
    }
    return row


async def _llm_scores(
    questions: List[Dict[str, Any]],
    student_map: Dict[str, str],
) -> Dict[str, Dict[str, Any]]:
    """Returns normalized questionNumber -> {allottedMarks, justification}."""
    settings = Settings()
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        api_key=settings.OPENAI_API_KEY,
        temperature=0.1,
        model_kwargs={"response_format": {"type": "json_object"}},
    )
    payload_questions = []
    for q in questions:
        if not isinstance(q, dict):
            continue
        norm = _normalize_qnum(q.get("questionNumber"))
        payload_questions.append(
            {
                "questionNumber": q.get("questionNumber"),
                "questionText": (q.get("questionText") or "")[:4000],
                "questionType": q.get("questionType"),
                "modelAnswer": (q.get("answer") or "")[:4000],
                "maxMarks": q.get("maxMarks"),
                "evaluationSteps": q.get("evaluationSteps"),
                "studentAnswer": (student_map.get(norm, ""))[:8000],
            }
        )
    body = {
        "questions": payload_questions,
        "instructions": (
            "For each question, assign allottedMarks (0 to maxMarks inclusive) and a short justification. "
            "Use evaluationSteps for partial credit when present. "
            "If studentAnswer is empty, use 0 marks."
        ),
    }
    prompt = (
        "You grade exam answers. Return JSON only with this shape:\n"
        '{"items":[{"questionNumber":"<string>","allottedMarks":<number>,"justification":"<string>"}]}\n'
        "questionNumber must match each input question exactly.\n\n"
        f"Input:\n{json.dumps(body, default=str)}"
    )
    try:
        resp = await llm.ainvoke([HumanMessage(content=prompt)])
        text = (resp.content or "").strip()
        parsed = json.loads(text) if text else {}
        items = parsed.get("items") or []
        if not isinstance(items, list):
            return {}
        out: Dict[str, Dict[str, Any]] = {}
        for it in items:
            if not isinstance(it, dict):
                continue
            k = _normalize_qnum(it.get("questionNumber"))
            if not k:
                continue
            try:
                marks = float(it.get("allottedMarks", 0))
            except (TypeError, ValueError):
                marks = 0.0
            out[k] = {
                "allottedMarks": marks,
                "justification": it.get("justification")
                if isinstance(it.get("justification"), str)
                else "",
            }
        return out
    except Exception as e:
        logger.error(f"do_evaluation LLM scoring failed: {e}")
        return {}


async def do_evaluation_impl(
    structured_answer_data: Dict[str, Any],
    question_paper_id: str,
    student_id: str,
    questions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    sid = (student_id or "").strip()
    qpid = (question_paper_id or "").strip()
    if not sid:
        return {
            "success": False,
            "message": "student_id is required",
            "errors": ["student_id cannot be empty"],
        }
    if not qpid:
        return {
            "success": False,
            "message": "question_paper_id is required",
            "errors": ["question_paper_id cannot be empty"],
        }
    if not isinstance(questions, list) or not questions:
        return {
            "success": False,
            "message": "questions list is required",
            "errors": ["Provide the questions array from get_questions_and_evaluation_steps"],
        }

    student_map = _student_answer_map(structured_answer_data or {})
    llm_by_norm = await _llm_scores(questions, student_map)

    answer_rows: List[Dict[str, Any]] = []
    total = 0.0
    for q in questions:
        if not isinstance(q, dict):
            continue
        norm = _normalize_qnum(q.get("questionNumber"))
        student_answer = student_map.get(norm, "")
        sc = llm_by_norm.get(norm)
        if sc:
            allotted = float(sc["allottedMarks"])
            justification = sc.get("justification") or ""
        else:
            allotted = 0.0
            justification = (
                "No answer provided."
                if not student_answer.strip()
                else "Could not complete automated scoring for this item."
            )
        max_m = q.get("maxMarks")
        if isinstance(max_m, (int, float)) and allotted > float(max_m):
            allotted = float(max_m)
        if isinstance(max_m, (int, float)) and allotted < 0:
            allotted = 0.0
        total += allotted
        answer_rows.append(_build_question_row(q, student_answer, allotted, justification))

    record_id = str(uuid.uuid4())
    now = datetime.utcnow()
    doc = {
        "_id": record_id,
        "studentId": sid,
        "questionPaperId": qpid,
        "totalMarks": total,
        "answer": answer_rows,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        from src.db.mongo_client import Database

        db = Database.get_async_database(AGENT_DB_NAME)
        coll = db[ANSWER_PAPERS_COLLECTION]
        await coll.insert_one(doc)
        return {
            "success": True,
            "message": "Evaluation stored in answer_papers",
            "answerPaperRecordId": record_id,
            "totalMarks": total,
        }
    except Exception as e:
        logger.error(f"do_evaluation ingest failed: {e}")
        return {
            "success": False,
            "message": str(e),
            "errors": [str(e)] if str(e) else ["Database insert failed"],
        }


def do_evaluation(
    structured_answer_data: Dict[str, Any],
    question_paper_id: str,
    student_id: str,
    questions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Match student answers to questions, assign marks and justifications, store answer paper.
    Pass the questions list returned by get_questions_and_evaluation_steps.
    """
    return run_coroutine_sync(
        do_evaluation_impl(
            structured_answer_data=structured_answer_data,
            question_paper_id=question_paper_id,
            student_id=student_id,
            questions=questions,
        )
    )
