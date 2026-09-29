# """
# Gemini OCR utilities. Used internally by agent tools, not exposed as tools.

# - extract_text_from_pdf(pdf_file) -> raw text
# - process_pdf_with_prompt(prompt, pdf_file) -> structured response from Gemini
# """

# from pathlib import Path
# from typing import Union

# from pdf2image import convert_from_bytes
# from google import genai

# from src import Settings, logger

# client = genai.Client(api_key=Settings().GEMINI_API_KEY)
# MODEL = "gemini-2.5-flash"


# def _pdf_to_bytes(pdf_file: Union[str, bytes]) -> bytes:
#     """Normalize PDF input to bytes."""
#     if isinstance(pdf_file, bytes):
#         return pdf_file
#     path = Path(pdf_file)
#     if not path.exists():
#         raise FileNotFoundError(f"PDF not found: {pdf_file}")
#     return path.read_bytes()


# async def _gemini_with_image(prompt: str, image) -> str:
#     """Send prompt and optional image to Gemini; return text."""
#     try:
#         contents = [prompt]
#         if image is not None:
#             contents.append(image)
#         response = client.models.generate_content(model=MODEL, contents=contents)
#         return response.text or ""
#     except Exception as e:
#         logger.error(f"Gemini call failed: {e}")
#         return ""


# async def extract_text_from_pdf(pdf_file: Union[str, bytes]) -> str:
#     """
#     Extract raw text from a PDF using Gemini OCR.

#     Args:
#         pdf_file: Path to PDF file (str) or PDF content as bytes.

#     Returns:
#         Extracted raw text from all pages concatenated.
#     """
#     raw = _pdf_to_bytes(pdf_file)
#     images = convert_from_bytes(raw, dpi=300)
#     full_text_parts = []
#     for i, image in enumerate(images):
#         logger.info(f"OCR page {i + 1}")
#         page_text = await _gemini_with_image(
#             "Extract all visible text exactly as written.", image=image
#         )
#         full_text_parts.append(page_text)
#     return "\n".join(full_text_parts)


# async def process_pdf_with_prompt(prompt: str, pdf_file: Union[str, bytes]) -> str:
#     """
#     Send prompt and PDF to Gemini; return structured response.

#     Extracts text from the PDF via OCR, then sends prompt + full text to Gemini
#     and returns the model response (e.g. JSON).

#     Args:
#         prompt: Instruction/prompt for Gemini.
#         pdf_file: Path to PDF file (str) or PDF content as bytes.

#     Returns:
#         Gemini response text (e.g. structured JSON string).
#     """
#     full_text = await extract_text_from_pdf(pdf_file)
#     combined = f"{prompt}\n\nDocument text:\n{full_text}"
#     return await _gemini_with_image(combined, image=None)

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


async def _gemini_with_image(prompt: str, image) -> tuple[str, dict]:
    """Send prompt and optional image to Gemini; return text and token usage."""
    try:
        contents = [prompt]
        if image is not None:
            contents.append(image)
        response = client.models.generate_content(model=MODEL, contents=contents)

        usage = {}
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            input_tokens    = response.usage_metadata.prompt_token_count or 0
            output_tokens   = response.usage_metadata.candidates_token_count or 0
            thinking_tokens = response.usage_metadata.thoughts_token_count or 0  # ✅ reasoning tokens
            usage = {
                "input_tokens":    input_tokens,
                "output_tokens":   output_tokens,
                "thinking_tokens": thinking_tokens,
                "total_tokens":    input_tokens + output_tokens + thinking_tokens,  # ✅ correct total
            }

        return response.text or "", usage
    except Exception as e:
        logger.error(f"Gemini call failed: {e}")
        return "", {}


async def extract_text_from_pdf(pdf_file: Union[str, bytes]) -> tuple[str, dict]:
    """
    Extract raw text from a PDF using Gemini OCR.
    Returns extracted text and aggregated token usage across all pages.
    """
    raw = _pdf_to_bytes(pdf_file)
    images = convert_from_bytes(raw, dpi=300)
    full_text_parts = []

    # ✅ Aggregate OCR tokens across all pages
    ocr_tokens = {"input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0, "total_tokens": 0}

    for i, image in enumerate(images):
        logger.info(f"OCR page {i + 1}")
        page_text, page_usage = await _gemini_with_image(
            "Extract all visible text exactly as written.", image=image
        )
        full_text_parts.append(page_text)

        # ✅ Sum up tokens per page
        ocr_tokens["input_tokens"]    += page_usage.get("input_tokens", 0)
        ocr_tokens["output_tokens"]   += page_usage.get("output_tokens", 0)
        ocr_tokens["thinking_tokens"] += page_usage.get("thinking_tokens", 0)  # ✅
        ocr_tokens["total_tokens"]    += page_usage.get("total_tokens", 0)
    return "\n".join(full_text_parts), ocr_tokens


async def process_pdf_with_prompt(prompt: str, pdf_file: Union[str, bytes]) -> tuple[str, dict]:
    """
    Send prompt and PDF to Gemini; return structured response and token breakdown.
    Returns: (response_text, token_breakdown)
    token_breakdown = {
        ocr_tokens: {...},      # tokens used for OCR (page by page)
        parsing_tokens: {...},  # tokens used for structured parsing
    }
    """
    full_text, ocr_tokens = await extract_text_from_pdf(pdf_file)

    combined = f"{prompt}\n\nDocument text:\n{full_text}"
    parsed_text, parsing_tokens = await _gemini_with_image(combined, image=None)

    # ✅ Log full breakdown in terminal
    logger.info("=" * 50)
    logger.info("Gemini Token Breakdown:")
    # logger.info(f"  [OCR]     Input: {ocr_tokens.get('input_tokens')}  |  Output: {ocr_tokens.get('output_tokens')}  |  Total: {ocr_tokens.get('total_tokens')}")
    # logger.info(f"  [PARSING] Input: {parsing_tokens.get('input_tokens')}  |  Output: {parsing_tokens.get('output_tokens')}  |  Total: {parsing_tokens.get('total_tokens')}")
    logger.info(f"  [OCR]     Input: {ocr_tokens.get('input_tokens')} | Output: {ocr_tokens.get('output_tokens')} | Thinking: {ocr_tokens.get('thinking_tokens', 0)} | Total: {ocr_tokens.get('total_tokens')}")
    logger.info(f"  [PARSING] Input: {parsing_tokens.get('input_tokens')} | Output: {parsing_tokens.get('output_tokens')} | Thinking: {parsing_tokens.get('thinking_tokens', 0)} | Total: {parsing_tokens.get('total_tokens')}")
    logger.info("=" * 50)

    token_breakdown = {
        "ocr_tokens":     ocr_tokens,
        "parsing_tokens": parsing_tokens,
    }

    return parsed_text, token_breakdown
