"""
Tool: extract_question_metadata – extract and merge question metadata from question paper and/or answer key PDFs.
Uses utils/gemini_ocr and merge_questions.
"""

import json
from typing import Any, Dict, List, Optional

from src import logger
from src.utils.gemini_ocr import process_pdf_with_prompt
from src.tools.merge_questions import merge_questions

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


# async def _extract_questions_from_pdf_async(pdf_path: str) -> List[Dict[str, Any]]:
#     """Extract questions list from a single PDF using Gemini OCR."""
#     prompt = f"""Extract all questions and answers from this exam document (question paper or answer key).
# {_EXTRACTION_SCHEMA}"""
#     try:
#         out = await process_pdf_with_prompt(prompt, pdf_path)
#         text = out.strip()
#         if text.startswith("```"):
#             lines = text.split("\n")
#             for i, line in enumerate(lines):
#                 if line.strip().startswith("```"):
#                     text = "\n".join(lines[i + 1 :])
#                     break
#             if text.endswith("```"):
#                 text = text.rsplit("```", 1)[0]
#         parsed = json.loads(text) if text else {}
#         return parsed.get("questions") or []
#     except Exception as e:
#         logger.error(f"PDF extraction failed for {pdf_path}: {e}")
#         return []

async def _extract_questions_from_pdf_async(pdf_path: str) -> tuple[List[Dict[str, Any]], dict]:
    """Extract questions list from a single PDF using Gemini OCR."""
    prompt = f"""Extract all questions and answers from this exam document (question paper or answer key).
{_EXTRACTION_SCHEMA}"""
    try:
        # ✅ Unpack tuple now returned by process_pdf_with_prompt
        out, token_breakdown = await process_pdf_with_prompt(prompt, pdf_path)
        text = out.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            for i, line in enumerate(lines):
                if line.strip().startswith("```"):
                    text = "\n".join(lines[i + 1:])
                    break
            if text.endswith("```"):
                text = text.rsplit("```", 1)[0]
        parsed = json.loads(text) if text else {}
        return parsed.get("questions") or [], token_breakdown
    except Exception as e:
        logger.error(f"PDF extraction failed for {pdf_path}: {e}")
        return [], {}


# async def extract_question_metadata_impl(
#     question_paper_pdf: Optional[str] = None,
#     answer_key_pdf: Optional[str] = None,
#     rubric: Optional[str] = None,
#     exam_details: Optional[Dict[str, Any]] = None,
#     additional_context: Optional[str] = None,
# ) -> Dict[str, Any]:
#     """
#     Extract and merge question metadata from question paper and/or answer key PDFs.
#     Processes answer key first; if complete, skips question paper. Returns structured_question_metadata.
#     """
#     exam_details = exam_details or {}
#     questions_from_key: List[Dict[str, Any]] = []
#     questions_from_paper: List[Dict[str, Any]] = []

#     if answer_key_pdf:
#         questions_from_key = await _extract_questions_from_pdf_async(answer_key_pdf)
#         if _has_complete_questions({"questions": questions_from_key}):
#             merged = questions_from_key
#         else:
#             if question_paper_pdf:
#                 questions_from_paper = await _extract_questions_from_pdf_async(question_paper_pdf)
#             merged = merge_questions(questions_from_paper, questions_from_key)
#     else:
#         if question_paper_pdf:
#             questions_from_paper = await _extract_questions_from_pdf_async(question_paper_pdf)
#             merged = questions_from_paper
#         else:
#             merged = []

#     for q in merged:
#         if isinstance(q, dict) and "supportedImages" not in q:
#             q["supportedImages"] = []

#     rubric_text = (rubric or "").strip()
#     has_any_answer = any(
#         isinstance(q, dict) and (q.get("answer") or "").strip()
#         for q in merged
#     )
#     answer_key_or_rubric_missing = not rubric_text and not has_any_answer

#     return {
#         "examId": exam_details.get("examId", ""),
#         "class": exam_details.get("class", ""),
#         "subject": exam_details.get("subject", ""),
#         "examType": exam_details.get("examType", ""),
#         "totalMarks": exam_details.get("totalMarks") or 0,
#         "durationMinutes": exam_details.get("durationMinutes") or 0,
#         "rubric": rubric_text,
#         "additionalContext": (additional_context or "").strip(),
#         "language": exam_details.get("language", "en"),
#         "questions": merged,
#         "answerKeyOrRubricMissing": answer_key_or_rubric_missing,
#     }

async def extract_question_metadata_impl(
    question_paper_pdf: Optional[str] = None,
    answer_key_pdf: Optional[str] = None,
    rubric: Optional[str] = None,
    exam_details: Optional[Dict[str, Any]] = None,
    additional_context: Optional[str] = None,
) -> Dict[str, Any]:
    exam_details = exam_details or {}
    questions_from_key: List[Dict[str, Any]] = []
    questions_from_paper: List[Dict[str, Any]] = []

    # ✅ Token aggregator
    def _add_tokens(total: dict, source: dict):
        for key in ["input_tokens", "output_tokens", "total_tokens"]:
            total[key] += source.get(key, 0)

    total_ocr_tokens     = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    total_parsing_tokens = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    if answer_key_pdf:
        questions_from_key, ak_tokens = await _extract_questions_from_pdf_async(answer_key_pdf)
        _add_tokens(total_ocr_tokens,     ak_tokens.get("ocr_tokens", {}))
        _add_tokens(total_parsing_tokens, ak_tokens.get("parsing_tokens", {}))

        if _has_complete_questions({"questions": questions_from_key}):
            merged = questions_from_key
        else:
            if question_paper_pdf:
                questions_from_paper, qp_tokens = await _extract_questions_from_pdf_async(question_paper_pdf)
                _add_tokens(total_ocr_tokens,     qp_tokens.get("ocr_tokens", {}))
                _add_tokens(total_parsing_tokens, qp_tokens.get("parsing_tokens", {}))
            merged = merge_questions(questions_from_paper, questions_from_key)
    else:
        if question_paper_pdf:
            questions_from_paper, qp_tokens = await _extract_questions_from_pdf_async(question_paper_pdf)
            _add_tokens(total_ocr_tokens,     qp_tokens.get("ocr_tokens", {}))
            _add_tokens(total_parsing_tokens, qp_tokens.get("parsing_tokens", {}))
            merged = questions_from_paper
        else:
            merged = []

    # ✅ Final summary log
    logger.info("=" * 55)
    logger.info("GEMINI TOTAL TOKEN USAGE:")
    logger.info(f"  [OCR]     Input: {total_ocr_tokens['input_tokens']} | Output: {total_ocr_tokens['output_tokens']} | Total: {total_ocr_tokens['total_tokens']}")
    logger.info(f"  [PARSING] Input: {total_parsing_tokens['input_tokens']} | Output: {total_parsing_tokens['output_tokens']} | Total: {total_parsing_tokens['total_tokens']}")
    logger.info("=" * 55)

    # rest of your existing code unchanged ↓
    for q in merged:
        if isinstance(q, dict) and "supportedImages" not in q:
            q["supportedImages"] = []

    rubric_text = (rubric or "").strip()
    has_any_answer = any(
        isinstance(q, dict) and (q.get("answer") or "").strip()
        for q in merged
    )
    answer_key_or_rubric_missing = not rubric_text and not has_any_answer

    return {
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
    """
    from src.utils.run_coroutine_sync import run_coroutine_sync

    return run_coroutine_sync(
        extract_question_metadata_impl(
            question_paper_pdf=question_paper_pdf,
            answer_key_pdf=answer_key_pdf,
            rubric=rubric,
            exam_details=exam_details,
            additional_context=additional_context,
        )
    )
