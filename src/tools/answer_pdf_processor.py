"""
Tool: answer_pdf_processor – OCR + structure student answer script into the answer schema.
"""

import json
from typing import Any, Dict, List

from src import logger
from src.utils.gemini_ocr import process_pdf_with_prompt
from src.utils.run_coroutine_sync import run_coroutine_sync

_ANSWER_SCHEMA = """
Return JSON ONLY. No other text.

{
  "answer": [
    {
      "questionNumber": "",
      "studentAnswer": ""
    }
  ]
}

Rules:
- Map each student response to questionNumber matching the exam (e.g. 1, 2a, 2b). Normalize 1(a) → 1a.
- studentAnswer is the student's work for that question (full text).
- If a question has no attempt, omit it or use empty studentAnswer.
- Do not invent answers; extract only what appears in the script.
"""


async def answer_pdf_processor_impl(answer_pdf: str) -> Dict[str, Any]:
    path = (answer_pdf or "").strip()
    if not path:
        return {
            "success": False,
            "message": "answer_pdf path is required",
            "errors": ["answer_pdf cannot be empty"],
        }

    prompt = f"""Extract student answers from this answer script PDF. Pair each solution with its question number.
{_ANSWER_SCHEMA}"""
    try:
        out = await process_pdf_with_prompt(prompt, path)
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
        answers: List[Dict[str, Any]] = parsed.get("answer") or []
        if not isinstance(answers, list):
            answers = []
        structured = {"answer": answers}
        return {
            "success": True,
            "message": "Extracted structured answer data",
            "structured_answer_data": structured,
        }
    except Exception as e:
        logger.error(f"answer_pdf_processor failed for {path}: {e}")
        return {
            "success": False,
            "message": str(e),
            "errors": [str(e)] if str(e) else ["Failed to process answer PDF"],
        }


def answer_pdf_processor(answer_pdf: str) -> Dict[str, Any]:
    """Process a student answer PDF into structured_answer_data (answer array)."""
    return run_coroutine_sync(answer_pdf_processor_impl(answer_pdf))
