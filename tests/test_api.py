"""API tests for FastAPI agent endpoints."""

from unittest.mock import patch, AsyncMock

import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


class TestHealth:
    def test_health_ok(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    def test_health_content_type(self):
        response = client.get("/health")
        assert "application/json" in response.headers.get("content-type", "")


class TestInvoke:
    @pytest.fixture
    def mock_evaluator_agent(self):
        with patch(
            "main.create_evaluator_agent",
            new_callable=AsyncMock,
        ) as m:
            m.return_value = {
                "result": {
                    "response": "graded",
                    "record_id": "ap-1",
                    "suggestions": [],
                },
                "metadata": {"session_id": "s1"},
            }
            yield m

    @pytest.fixture
    def mock_questions_agent(self):
        with patch(
            "main.create_questions_processor_agent",
            new_callable=AsyncMock,
        ) as m:
            m.return_value = {
                "result": {
                    "response": "ok",
                    "record_id": "qp-1",
                    "suggestions": [],
                },
                "metadata": {"session_id": "s1"},
            }
            yield m

    @pytest.mark.questions_processor
    def test_invoke_questions_processor(self, mock_questions_agent):
        response = client.post(
            "/invoke",
            json={
                "agent_type": "questions_processor",
                "user_prompt": "Process my paper",
                "user_id": "u1",
                "session_id": "s1",
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["result"]["record_id"] == "qp-1"
        assert body["metadata"]["agent_type"] == "questions_processor"
        mock_questions_agent.assert_awaited_once()

    @pytest.mark.evaluator
    def test_invoke_evaluator(self, mock_evaluator_agent):
        response = client.post(
            "/invoke",
            json={
                "agent_type": "evaluator",
                "user_prompt": "Grade script at /tmp/a.pdf paper id x student y",
                "user_id": "u1",
                "session_id": "s1",
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["result"]["record_id"] == "ap-1"
        assert body["metadata"]["agent_type"] == "evaluator"
        mock_evaluator_agent.assert_awaited_once()

    @pytest.mark.questions_processor
    def test_invoke_empty_prompt(self):
        response = client.post(
            "/invoke",
            json={
                "agent_type": "questions_processor",
                "user_prompt": "   ",
                "user_id": "u1",
                "session_id": "s1",
            },
        )
        assert response.status_code == 200
        assert "error" in response.json()["result"]

    def test_invoke_missing_fields(self):
        response = client.post("/invoke", json={"user_prompt": "hi"})
        assert response.status_code == 422
