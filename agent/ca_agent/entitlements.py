"""Entitlement maths. Plain Python on purpose: the LLM never does arithmetic."""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal

from .models import ActionType, Entitlement, HolderPosition, NoticeFields, Summary

CENT = Decimal("0.01")


def compute_entitlements(notice: NoticeFields, holders: list[HolderPosition]) -> list[Entitlement]:
    results: list[Entitlement] = []
    for h in holders:
        ent = Entitlement(holder_id=h.holder_id, name=h.name, shares_held=h.shares)
        if notice.action_type is ActionType.CASH_DIVIDEND:
            assert notice.amount_per_share is not None
            ent.cash_amount = (Decimal(h.shares) * notice.amount_per_share).quantize(CENT, rounding=ROUND_HALF_EVEN)
        elif notice.action_type is ActionType.STOCK_SPLIT:
            assert notice.ratio_new and notice.ratio_old
            exact = Decimal(h.shares) * notice.ratio_new / notice.ratio_old
            whole = int(exact)  # floor, shares are non-negative
            ent.new_shares = whole
            ent.fractional_shares = exact - whole
            if ent.fractional_shares > 0:
                ent.flags.append("fractional_share_cash_in_lieu")
        results.append(ent)
    return results


def summarize(entitlements: list[Entitlement]) -> Summary:
    return Summary(
        holders=len(entitlements),
        total_shares=sum(e.shares_held for e in entitlements),
        total_cash=sum((e.cash_amount for e in entitlements), Decimal("0.00")),
        total_new_shares=sum(e.new_shares or 0 for e in entitlements),
        fractional_holders=sum(1 for e in entitlements if e.fractional_shares > 0),
    )


def self_check(notice: NoticeFields, issuer_name: str, entitlements: list[Entitlement]) -> list[str]:
    """Independent re-computation. Returns a list of problems; empty means the check passed."""
    problems: list[str] = []
    if not entitlements and notice.action_type is not ActionType.NAME_CHANGE:
        problems.append("No holders of record on the record date")

    if _norm(issuer_name) not in _norm(notice.issuer_name) and _norm(notice.issuer_name) not in _norm(issuer_name):
        problems.append(f"Issuer in notice ({notice.issuer_name!r}) does not match registry ({issuer_name!r})")

    summary = summarize(entitlements)
    if notice.action_type is ActionType.CASH_DIVIDEND and notice.amount_per_share is not None:
        expected = Decimal(summary.total_shares) * notice.amount_per_share
        # Each holder is rounded to the cent, so the total can drift by at most half a cent per holder.
        tolerance = CENT / 2 * max(summary.holders, 1)
        if abs(summary.total_cash - expected) > tolerance:
            problems.append(f"Cash total {summary.total_cash} differs from expected {expected}")
    if notice.action_type is ActionType.STOCK_SPLIT and notice.ratio_new and notice.ratio_old:
        expected_new = Decimal(summary.total_shares) * notice.ratio_new / notice.ratio_old
        fractional = sum((e.fractional_shares for e in entitlements), Decimal("0"))
        if Decimal(summary.total_new_shares) + fractional != expected_new:
            problems.append("New share total plus fractions does not equal shares x ratio")
    return problems


def _norm(text: str) -> str:
    stop = {"inc", "corp", "ltd", "limited", "corporation", "the", "of"}
    words = "".join(c.lower() if c.isalnum() else " " for c in text).split()
    return " ".join(w for w in words if w not in stop)
