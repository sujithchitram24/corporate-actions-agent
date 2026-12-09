"""The LangGraph agent.

parse_notice -> lookup_registry -> compute_entitlements -> self_check -> human_approval -> draft_communication

* parse_notice retries with the validation error as feedback (up to MAX_PARSE_ATTEMPTS).
* Any failure routes to needs_review instead of guessing.
* human_approval pauses the graph (LangGraph interrupt) until a reviewer approves or rejects.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal, TypedDict

import structlog
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .entitlements import compute_entitlements, self_check, summarize
from .models import ActionType, Entitlement, NoticeFields, Security
from .parsing import NoticeParser, ParseError
from .registry import Registry, RegistryUnavailable

log = structlog.get_logger()
MAX_PARSE_ATTEMPTS = 3

Status = Literal["running", "awaiting_approval", "approved", "rejected", "needs_review"]


class AgentState(TypedDict, total=False):
    notice_text: str
    notice: NoticeFields | None
    parse_attempts: int
    parse_error: str | None
    parse_retryable: bool
    security: Security | None
    entitlements: list[Entitlement]
    problems: list[str]
    status: Status
    reviewer: str | None
    review_comment: str | None
    communication: str | None
    steps: list[str]


def _step(state: AgentState, name: str) -> list[str]:
    return [*state.get("steps", []), name]


def build_graph(parser: NoticeParser, registry: Registry, checkpointer: Any | None = None):
    async def parse_notice(state: AgentState) -> dict:
        attempts = state.get("parse_attempts", 0) + 1
        try:
            notice = parser.parse(state["notice_text"], feedback=state.get("parse_error"))
        except ParseError as exc:
            log.warning("parse_failed", attempt=attempts, parser=parser.name, error=str(exc))
            return {
                "parse_attempts": attempts,
                "parse_error": str(exc),
                "parse_retryable": exc.retryable,
                "steps": _step(state, "parse_notice"),
            }
        log.info("parsed", attempt=attempts, action=notice.action_type.value, ticker=notice.ticker)
        return {
            "notice": notice,
            "parse_attempts": attempts,
            "parse_error": None,
            "steps": _step(state, "parse_notice"),
        }

    def after_parse(state: AgentState) -> str:
        if state.get("notice"):
            return "lookup_registry"
        if state.get("parse_retryable", True) and state["parse_attempts"] < MAX_PARSE_ATTEMPTS:
            return "parse_notice"
        return "needs_review"

    async def lookup_registry(state: AgentState) -> dict:
        notice = state["notice"]
        assert notice is not None
        try:
            security = await registry.get_security(notice.ticker)
            holders = [] if security is None else await registry.get_holders(notice.ticker, notice.record_date)
        except RegistryUnavailable as exc:
            log.error("registry_failed", error=str(exc))
            return {"problems": [f"Registry error: {exc}"], "steps": _step(state, "lookup_registry")}
        if security is None:
            return {
                "problems": [f"Ticker {notice.ticker} is not in the registry"],
                "steps": _step(state, "lookup_registry"),
            }
        log.info("registry_lookup", ticker=notice.ticker, holders=len(holders))
        entitlements = compute_entitlements(notice, holders)
        return {
            "security": security,
            "entitlements": entitlements,
            "problems": [],
            "steps": _step(state, "lookup_registry"),
        }

    def after_lookup(state: AgentState) -> str:
        return "self_check" if state.get("security") else "needs_review"

    async def check(state: AgentState) -> dict:
        notice, security = state["notice"], state["security"]
        assert notice is not None and security is not None
        problems = self_check(notice, security.issuer_name, state.get("entitlements", []))
        log.info("self_check", passed=not problems, problems=problems)
        return {"problems": problems, "steps": _step(state, "self_check")}

    async def human_approval(state: AgentState) -> dict:
        summary = summarize(state.get("entitlements", []))
        decision = interrupt(
            {
                "question": "Approve these entitlements?",
                "problems": state.get("problems", []),
                "summary": summary.model_dump(mode="json"),
            }
        )
        approved = bool(decision.get("approved"))
        log.info("review_decision", approved=approved, reviewer=decision.get("reviewer"))
        return {
            "status": "approved" if approved else "rejected",
            "reviewer": decision.get("reviewer"),
            "review_comment": decision.get("comment"),
            "steps": _step(state, "human_approval"),
        }

    def after_approval(state: AgentState) -> str:
        return "draft_communication" if state["status"] == "approved" else END

    async def draft_communication(state: AgentState) -> dict:
        notice, security = state["notice"], state["security"]
        assert notice is not None and security is not None
        return {
            "communication": draft_notice(notice, security, state.get("entitlements", [])),
            "steps": _step(state, "draft_communication"),
        }

    async def needs_review(state: AgentState) -> dict:
        problems = list(state.get("problems", []))
        if state.get("parse_error"):
            attempts = state["parse_attempts"]
            problems.append(f"Could not parse notice after {attempts} attempt(s): {state['parse_error']}")
        log.warning("needs_review", problems=problems)
        return {"status": "needs_review", "problems": problems, "steps": _step(state, "needs_review")}

    g = StateGraph(AgentState)
    g.add_node("parse_notice", parse_notice)
    g.add_node("lookup_registry", lookup_registry)
    g.add_node("self_check", check)
    g.add_node("human_approval", human_approval)
    g.add_node("draft_communication", draft_communication)
    g.add_node("needs_review", needs_review)
    g.add_edge(START, "parse_notice")
    g.add_conditional_edges("parse_notice", after_parse, ["parse_notice", "lookup_registry", "needs_review"])
    g.add_conditional_edges("lookup_registry", after_lookup, ["self_check", "needs_review"])
    g.add_edge("self_check", "human_approval")
    g.add_conditional_edges("human_approval", after_approval, ["draft_communication", END])
    g.add_edge("draft_communication", END)
    g.add_edge("needs_review", END)
    return g.compile(checkpointer=checkpointer or new_checkpointer())


def new_checkpointer() -> MemorySaver:
    """In-memory checkpointer that only deserializes this package's own model types."""
    allowed = [("ca_agent.models", name) for name in ("ActionType", "NoticeFields", "Security", "Entitlement")]
    return MemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=allowed))


def draft_notice(notice: NoticeFields, security: Security, entitlements: list[Entitlement]) -> str:
    """Template-based holder notice. Every figure comes from the computed entitlements."""
    s = summarize(entitlements)
    head = f"Notice to holders of {security.issuer_name} ({security.ticker})"
    record = f"Holders of record at the close of business on {notice.record_date:%B %d, %Y}"
    if notice.action_type is ActionType.CASH_DIVIDEND:
        body = (
            f"{record} will receive a cash dividend of {notice.currency or security.currency} "
            f"{notice.amount_per_share} per share, payable on {_fmt(notice.payment_date)}. "
            f"{s.holders} holders will receive a total of {s.total_cash:,.2f}."
        )
    elif notice.action_type is ActionType.STOCK_SPLIT:
        kind = "consolidation" if (notice.ratio_new or 0) < (notice.ratio_old or 0) else "split"
        body = (
            f"{record} are subject to a {notice.ratio_new}-for-{notice.ratio_old} share {kind} "
            f"effective {_fmt(notice.payment_date)}. {s.total_shares:,} shares become {s.total_new_shares:,}; "
            f"{s.fractional_holders} holders will receive cash in lieu of fractional shares."
        )
    else:
        body = (
            f"{security.issuer_name} will change its name to {notice.new_name}, "
            f"effective {_fmt(notice.payment_date)}. No action is required by holders."
        )
    return f"{head}\n\n{body}\n"


def _fmt(d: date | None) -> str:
    return f"{d:%B %d, %Y}" if d else "a date to be announced"


__all__ = ["AgentState", "Command", "build_graph", "draft_notice"]
