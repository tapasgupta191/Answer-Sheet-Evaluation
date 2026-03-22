"""Smoke: evaluator agent exposes the tools from product docs."""

import pytest


@pytest.mark.evaluator
def test_evaluator_tools():
    from src.agents.evaluator.agent_factory import get_tools

    names = {fn.__name__ for fn in get_tools()}
    assert names == {
        "answer_pdf_processor",
        "get_questions_and_evaluation_steps",
        "do_evaluation",
    }
