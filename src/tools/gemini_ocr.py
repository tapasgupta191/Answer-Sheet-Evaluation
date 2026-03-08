from typing import Dict, List
import json
import requests  # noqa: F401
from pdf2image import convert_from_bytes
from google import genai

from src import Settings, logger

# ---------------------------------
# Gemini Client
# ---------------------------------

client = genai.Client(api_key=Settings().GEMINI_API_KEY)
MODEL = "gemini-2.5-flash"


# ---------------------------------
# Gemini Wrapper
# ---------------------------------
async def _gemini_call(prompt: str, image=None) -> str:
    try:
        contents = [prompt]

        if image is not None:
            contents.append(image)

        response = client.models.generate_content(model=MODEL, contents=contents)
        return response.text or ""
    except Exception as e:
        logger.error(f"Gemini call failed: {e}")
        return ""


# ---------------------------------
# Safe JSON Parser
# ---------------------------------
def _safe_json_parse(text: str) -> Dict:
    try:
        return json.loads(text)
    except Exception:
        logger.warning("LLM returned invalid JSON")
        return {"questions": []}


# ---------------------------------
# OCR + STRUCTURED EXTRACTION
# ---------------------------------
async def process_questions_pdf(pdfUrl: str) -> Dict:
    """
    Process a full exam PDF (question paper or answer key).

    Returns:
    {
        "questions": [...],
        "raw_content": [
            {"page": 1, "text": "..."}
        ]
    }
    """

    raw_pages: List[Dict] = []
    full_text = ""

    try:
        response = requests.get(pdfUrl)
        response.raise_for_status()

        images = convert_from_bytes(response.content, dpi=300)

        for i, image in enumerate(images):
            logger.info(f"OCR page {i+1}")

            page_text = await _gemini_call(
                "Extract all visible text exactly as written.", image=image
            )

            raw_pages.append({"page": i + 1, "text": page_text})
            full_text += page_text + "\n"

    except Exception as e:
        logger.error(f"OCR failed: {e}")

    # ---------------------------------
    # STRUCTURED QUESTION EXTRACTION
    # ---------------------------------
    prompt = f"""
Extract all questions and answers from the exam document.

The document may be:
- question paper
- answer key
- mixed

Return JSON ONLY.

Schema:

{{
  "questions": [
    {{
      "questionNumber": "",
      "questionText": "",
      "questionType": "",
      "answer": "",
      "maxMarks": null,
      "evaluationSteps": [
        {{
          "stepId": null,
          "description": "",
          "marks": null
        }}
      ]
    }}
  ]
}}

Rules:
- If information is missing keep fields empty.
- Do not invent data.
- Extract everything available.
- Normalize numbering (1(a) → 1a).
- Preserve mathematical expressions.

Document Text:
{full_text}
"""

    structured_output = await _gemini_call(prompt)
    parsed = _safe_json_parse(structured_output)

    return {"questions": parsed.get("questions", []), "raw_content": raw_pages}
