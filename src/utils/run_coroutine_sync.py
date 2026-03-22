"""
Run async coroutines from sync code (e.g. LangChain tools) even when a loop is already
running (FastAPI / asyncio handlers). Uses a dedicated thread with its own event loop.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
from typing import Any, Coroutine, TypeVar

T = TypeVar("T")


def run_coroutine_sync(coro: Coroutine[Any, Any, T]) -> T:
    """
    Run *coro* to completion and return its result.

    Safe to call from an async request handler: avoids asyncio.run() on a running loop.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    def _in_thread() -> T:
        return asyncio.run(coro)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(_in_thread)
        return future.result()
