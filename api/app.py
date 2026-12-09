"""FastAPI back end: submit a notice, review the agent's result, approve or reject it.

Run with: PYTHONPATH=agent uvicorn --factory api.app:create_app --port 8000
"""

from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from typing import Any

import structlog
from ca_agent import configure_logging
from ca_agent.entitlements import summarize
from ca_agent.graph import Command, build_graph
from ca_agent.parsing import NoticeParser, make_parser
from ca_agent.registry import InMemoryRegistry, McpRegistry, Registry
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

log = structlog.get_logger()
MAX_NOTICE_CHARS = 20_000


class RunRequest(BaseModel):
    notice_text: str = Field(min_length=20, max_length=MAX_NOTICE_CHARS)


class Decision(BaseModel):
    approved: bool
    reviewer: str = Field(min_length=1, max_length=100)
    comment: str | None = Field(default=None, max_length=2000)


def create_app(registry: Registry | None = None, parser: NoticeParser | None = None) -> FastAPI:
    configure_logging()
    if registry is None and os.environ.get("CA_REGISTRY") == "memory":
        registry = InMemoryRegistry()  # offline demo / end-to-end tests without Postgres
    runs: dict[str, dict[str, Any]] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if registry is not None:
            app.state.graph = build_graph(parser or make_parser(), registry)
            yield
            return
        async with McpRegistry() as mcp_registry:
            app.state.graph = build_graph(parser or make_parser(), mcp_registry)
            yield

    app = FastAPI(title="Corporate Actions Agent", lifespan=lifespan)

    async def view(run_id: str) -> dict[str, Any]:
        if run_id not in runs:
            raise HTTPException(status_code=404, detail="Run not found")
        snapshot = await app.state.graph.aget_state(runs[run_id])
        state = snapshot.values
        status = "awaiting_approval" if "human_approval" in snapshot.next else state.get("status", "running")
        notice = state.get("notice")
        entitlements = state.get("entitlements", [])
        return {
            "run_id": run_id,
            "status": status,
            "notice": notice.model_dump(mode="json") if notice else None,
            "security": state["security"].model_dump() if state.get("security") else None,
            "summary": summarize(entitlements).model_dump(mode="json") if entitlements else None,
            "entitlements": [e.model_dump(mode="json") for e in entitlements],
            "problems": state.get("problems", []),
            "steps": state.get("steps", []),
            "parse_attempts": state.get("parse_attempts", 0),
            "reviewer": state.get("reviewer"),
            "review_comment": state.get("review_comment"),
            "communication": state.get("communication"),
        }

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/runs", status_code=201)
    async def create_run(req: RunRequest) -> dict[str, Any]:
        run_id = uuid.uuid4().hex
        runs[run_id] = {"configurable": {"thread_id": run_id}}
        structlog.contextvars.bind_contextvars(run_id=run_id)
        try:
            await app.state.graph.ainvoke({"notice_text": req.notice_text}, runs[run_id])
        finally:
            structlog.contextvars.unbind_contextvars("run_id")
        return await view(run_id)

    @app.get("/api/runs/{run_id}")
    async def get_run(run_id: str) -> dict[str, Any]:
        return await view(run_id)

    @app.post("/api/runs/{run_id}/decision")
    async def decide(run_id: str, decision: Decision) -> dict[str, Any]:
        current = await view(run_id)
        if current["status"] != "awaiting_approval":
            raise HTTPException(status_code=409, detail=f"Run is {current['status']}, not awaiting approval")
        structlog.contextvars.bind_contextvars(run_id=run_id)
        try:
            await app.state.graph.ainvoke(Command(resume=decision.model_dump()), runs[run_id])
        finally:
            structlog.contextvars.unbind_contextvars("run_id")
        return await view(run_id)

    return app
