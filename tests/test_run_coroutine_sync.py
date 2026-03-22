"""run_coroutine_sync must work under pytest and under an active asyncio loop (FastAPI-style)."""

from __future__ import annotations

import asyncio

import pytest

from src.utils.run_coroutine_sync import run_coroutine_sync

pytestmark = pytest.mark.questions_processor


async def _returns_value(x: int) -> int:
    return x


def test_run_coroutine_sync_no_running_loop():
    assert run_coroutine_sync(_returns_value(42)) == 42


def test_run_coroutine_sync_with_running_loop():
    async def caller() -> int:
        return run_coroutine_sync(_returns_value(7))

    assert asyncio.run(caller()) == 7
