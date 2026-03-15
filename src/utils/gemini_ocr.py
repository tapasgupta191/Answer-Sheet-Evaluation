"""
Gemini OCR utilities. Used internally by agent tools, not exposed as tools.

- extract_text_from_pdf(pdf_file) -> raw text
- process_pdf_with_prompt(prompt, pdf_file) -> structured response from Gemini
"""

from pathlib import Path
from typing import Union

from pdf2image import convert_from_bytes
from google import genai

from src import Settings, logger

client = genai.Client(api_key=Settings().GEMINI_API_KEY)
MODEL = "gemini-2.5-flash"


def _pdf_to_bytes(pdf_file: Union[str, bytes]) -> bytes:
    """Normalize PDF input to bytes."""
    if isinstance(pdf_file, bytes):
        return pdf_file
    path = Path(pdf_file)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_file}")
    return path.read_bytes()


async def _gemini_with_image(prompt: str, image) -> str:
    """Send prompt and optional image to Gemini; return text."""
    try:
        contents = [prompt]
        if image is not None:
            contents.append(image)
        response = client.models.generate_content(model=MODEL, contents=contents)
        return response.text or ""
    except Exception as e:
        logger.error(f"Gemini call failed: {e}")
        return ""


async def extract_text_from_pdf(pdf_file: Union[str, bytes]) -> str:
    """
    Extract raw text from a PDF using Gemini OCR.

    Args:
        pdf_file: Path to PDF file (str) or PDF content as bytes.

    Returns:
        Extracted raw text from all pages concatenated.
    """
    raw = _pdf_to_bytes(pdf_file)
    images = convert_from_bytes(raw, dpi=300)
    full_text_parts = []
    for i, image in enumerate(images):
        logger.info(f"OCR page {i + 1}")
        page_text = await _gemini_with_image(
            "Extract all visible text exactly as written.", image=image
        )
        full_text_parts.append(page_text)
    return "\n".join(full_text_parts)


async def process_pdf_with_prompt(prompt: str, pdf_file: Union[str, bytes]) -> str:
    """
    Send prompt and PDF to Gemini; return structured response.

    Extracts text from the PDF via OCR, then sends prompt + full text to Gemini
    and returns the model response (e.g. JSON).

    Args:
        prompt: Instruction/prompt for Gemini.
        pdf_file: Path to PDF file (str) or PDF content as bytes.

    Returns:
        Gemini response text (e.g. structured JSON string).
    """
    full_text = await extract_text_from_pdf(pdf_file)
    combined = f"{prompt}\n\nDocument text:\n{full_text}"
    return await _gemini_with_image(combined, image=None)
