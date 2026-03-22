"""Smoke: question processor exposes the tools from product docs."""

import pytest


@pytest.mark.questions_processor
def test_questions_processor_tools():
    from src.agents.questions_processor.agent_factory import get_tools

    names = {fn.__name__ for fn in get_tools()}
    assert names == {
        "extract_question_metadata",
        "validate_and_ingest_questions",
        "get_question_paper_record",
    }
