"""
Question-processor tools: schema validation, mocked OCR paths, Mongo ingest.

Default sample PDFs live under tests/fixtures/sslc_subjective/.
Override with SUBJECTIVE_SAMPLE_QUESTION_PAPER / SUBJECTIVE_SAMPLE_ANSWER_KEY if needed.
Tests use mocked OCR unless you run extraction without mocks elsewhere.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.tools.extract_question_metadata import extract_question_metadata
from src.tools.validate_and_ingest_questions import validate_and_ingest_questions

pytestmark = pytest.mark.questions_processor


def test_validate_and_ingest_rejects_missing_questions_array():
    out = validate_and_ingest_questions({"examId": "e1"})
    assert out["success"] is False
    assert "errors" in out
    assert any("questions" in e.lower() for e in out["errors"])


def test_validate_and_ingest_rejects_empty_question_number():
    payload = {
        "questions": [{"questionNumber": "", "questionText": "Q"}],
    }
    out = validate_and_ingest_questions(payload)
    assert out["success"] is False
    assert any("questionNumber" in e for e in out["errors"])


def test_validate_and_ingest_success_inserts_document():
    # mock_coll = MagicMock()
    # mock_coll.insert_one = AsyncMock(return_value=MagicMock(inserted_id="rid"))
    # mock_db = MagicMock()
    # mock_db.__getitem__ = MagicMock(return_value=mock_coll)

    mock_coll = MagicMock()
    mock_coll.insert_one = MagicMock(return_value=MagicMock(inserted_id="rid"))
    mock_db = MagicMock()
    mock_db.__getitem__ = MagicMock(return_value=mock_coll)

    payload = {
        "examId": "unit-test",
        "class": "10",
        "subject": "Mathematics",
        "examType": "practice",
        "totalMarks": 7,
        "durationMinutes": 30,
        "rubric": "",
        "additionalContext": "",
        "language": "en",
        "questions": [
            {
                "questionNumber": "1",
                "questionText": "Solve for x: 2x + 3 = 11",
                "questionType": "shortAnswer",
                "answer": "x = 4",
                "maxMarks": 5,
                "evaluationSteps": [
                    {"stepId": 1, "description": "Rearrange", "marks": 2},
                    {"stepId": 2, "description": "Solve", "marks": 3},
                ],
                "supportedImages": [],
            },
            {
                "questionNumber": "2a",
                "questionText": "Derivative of x^2",
                "questionType": "shortAnswer",
                "answer": "2x",
                "maxMarks": 1,
                "evaluationSteps": None,
                "supportedImages": [],
            },
            {
                "questionNumber": "2b",
                "questionText": "Integral of 2x",
                "questionType": "shortAnswer",
                "answer": "x^2 + C",
                "maxMarks": 1,
                "evaluationSteps": None,
                "supportedImages": [],
            },
        ],
    }

    # with patch(
    #     "src.db.mongo_client.Database.get_async_database",
    #     return_value=mock_db,
    # ):
    #     out = validate_and_ingest_questions(payload)

    # assert out["success"] is True
    # assert out.get("questionPaperRecordId")
    # mock_coll.insert_one.assert_awaited_once()
    # doc = mock_coll.insert_one.await_args.args[0]
    # assert doc["_id"] == out["questionPaperRecordId"]
    # assert len(doc["questions"]) == 3

    with patch("src.db.mongo_client.Database.get_database", return_value=mock_db):
        out = validate_and_ingest_questions(payload)

    assert out["success"] is True
    assert out.get("questionPaperRecordId")
    mock_coll.insert_one.assert_called_once()
    doc = mock_coll.insert_one.call_args.args[0]
    assert doc["_id"] == out["questionPaperRecordId"]
    assert len(doc["questions"]) == 3


def test_extract_question_metadata_answer_key_only_mocked_ocr(tmp_path):
    """OCR mocked; path is arbitrary (no PDF generation in repo)."""
    mock_json = json.dumps(
        {
            "questions": [
                {
                    "questionNumber": "1",
                    "questionText": "Solve for x: 2x + 3 = 11",
                    "questionType": "shortAnswer",
                    "answer": "x = 4",
                    "maxMarks": 5,
                    "evaluationSteps": None,
                }
            ]
        }
    )
    fake_path = tmp_path / "answer_key.pdf"
    with patch(
        "src.tools.extract_question_metadata.process_pdf_with_prompt",
        new_callable=AsyncMock,
        return_value=mock_json,
    ):
        out = extract_question_metadata(answer_key_pdf=str(fake_path))

    assert out.get("questions")
    assert out["questions"][0]["questionNumber"] == "1"
    assert out["questions"][0].get("answer") == "x = 4"


def test_extract_question_metadata_merges_paper_and_key_mocked(tmp_path):
    paper = tmp_path / "question_paper.pdf"
    key = tmp_path / "answer_key.pdf"

    async def fake_ocr(prompt: str, pdf_path: str):
        p = str(pdf_path).replace("\\", "/")
        if str(paper).replace("\\", "/") in p or p.endswith("question_paper.pdf"):
            return json.dumps(
                {
                    "questions": [
                        {
                            "questionNumber": "1",
                            "questionText": "Solve for x: 2x + 3 = 11",
                            "questionType": "shortAnswer",
                            "answer": "",
                            "maxMarks": 5,
                            "evaluationSteps": None,
                        }
                    ]
                }
            )
        return json.dumps(
            {
                "questions": [
                    {
                        "questionNumber": "1",
                        "questionText": "",
                        "questionType": "shortAnswer",
                        "answer": "x = 4",
                        "maxMarks": 5,
                        "evaluationSteps": None,
                    }
                ]
            }
        )

    with patch(
        "src.tools.extract_question_metadata.process_pdf_with_prompt",
        side_effect=fake_ocr,
    ):
        out = extract_question_metadata(
            question_paper_pdf=str(paper),
            answer_key_pdf=str(key),
        )

    assert len(out["questions"]) >= 1
    assert out["questions"][0].get("answer")


def test_repo_sslc_sample_pdfs_with_mocked_ocr():
    """
    Uses PDFs under tests/fixtures/sslc_subjective/.
    Override with SUBJECTIVE_SAMPLE_QUESTION_PAPER / SUBJECTIVE_SAMPLE_ANSWER_KEY if needed.
    OCR is mocked (no live Gemini).
    """
    samples_dir = Path(__file__).resolve().parent / "fixtures" / "sslc_subjective"
    qp = (os.environ.get("SUBJECTIVE_SAMPLE_QUESTION_PAPER") or "").strip()
    ak = (os.environ.get("SUBJECTIVE_SAMPLE_ANSWER_KEY") or "").strip()
    if not qp:
        qp = str(samples_dir / "SSLC2025_2026_QP - 81E_MQP_1.pdf")
    if not ak:
        ak = str(samples_dir / "SSLC2025_2026_QP - 81E_MA_1.pdf")
    if not Path(qp).is_file() or not Path(ak).is_file():
        pytest.skip(
            "Sample PDFs missing under tests/fixtures/sslc_subjective or invalid env paths."
        )
    assert qp.lower().endswith(".pdf")
    assert ak.lower().endswith(".pdf")

    mock_json = json.dumps(
        {
            "questions": [
                {
                    "questionNumber": "1",
                    "questionText": "placeholder from mock",
                    "questionType": "shortAnswer",
                    "answer": "placeholder",
                    "maxMarks": 1,
                    "evaluationSteps": None,
                }
            ]
        }
    )
    with patch(
        "src.tools.extract_question_metadata.process_pdf_with_prompt",
        new_callable=AsyncMock,
        return_value=mock_json,
    ):
        out = extract_question_metadata(question_paper_pdf=qp, answer_key_pdf=ak)

    assert out.get("questions")
