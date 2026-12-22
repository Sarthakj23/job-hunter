"""Wrap agent/graph.py so worker/runner.py can drive it. Imports the heavy deps."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

from app.config import get_settings

log = logging.getLogger(__name__)


class LangGraphAgent:
    def __init__(self, graph: Any) -> None:
        self.graph = graph

    def stream(self, payload: Any, config: dict) -> Iterator[dict[str, Any]]:
        yield from self.graph.stream(payload, config, stream_mode="updates")

    def get_state(self, config: dict) -> Any:
        return self.graph.get_state(config)

    def resume_payload(self, approved_job_ids: list[str], submit: bool) -> Any:
        from agent.graph import resume_command

        return resume_command(approved_job_ids, submit)


@lru_cache
def _memory_graph() -> Any:
    from agent.graph import build_graph

    log.warning("No Postgres configured: using in-memory checkpoints (paused runs die with the worker).")
    return build_graph()


@contextmanager
def open_agent() -> Iterator[LangGraphAgent]:
    """Postgres checkpoints in Docker, so a paused run can be resumed by any worker,
    hours later, after restarts. In-memory only for local runs without Postgres."""
    from agent.graph import build_graph

    url = get_settings().checkpoint_url
    if url.startswith("postgresql://"):
        from langgraph.checkpoint.postgres import PostgresSaver

        with PostgresSaver.from_conn_string(url) as saver:
            saver.setup()  # idempotent: creates the checkpoint tables once
            yield LangGraphAgent(build_graph(checkpointer=saver))
    else:
        yield LangGraphAgent(_memory_graph())
