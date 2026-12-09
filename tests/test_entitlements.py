from decimal import Decimal

from ca_agent.entitlements import compute_entitlements, self_check, summarize
from ca_agent.models import HolderPosition, NoticeFields

HOLDERS = [
    HolderPosition(holder_id=i, name=f"H{i}", province="ON", shares=s) for i, s in enumerate([100, 333, 1, 75], 1)
]


def notice(**kw) -> NoticeFields:
    base = {"issuer_name": "Maple Leaf Rail Corp.", "ticker": "MAPL", "record_date": "2027-01-15"}
    return NoticeFields.model_validate(base | kw)


def test_cash_dividend_rounds_half_even_per_holder():
    ents = compute_entitlements(notice(action_type="cash_dividend", amount_per_share="0.125"), HOLDERS)
    # 333 x 0.125 = 41.625 -> 41.62 (half-even); 1 x 0.125 = 0.125 -> 0.12; 75 x 0.125 = 9.375 -> 9.38
    assert [e.cash_amount for e in ents] == [Decimal("12.50"), Decimal("41.62"), Decimal("0.12"), Decimal("9.38")]


def test_split_floors_and_flags_fractions():
    ents = compute_entitlements(notice(action_type="stock_split", ratio_new=3, ratio_old=2), HOLDERS)
    assert [e.new_shares for e in ents] == [150, 499, 1, 112]
    assert [e.fractional_shares for e in ents] == [Decimal("0"), Decimal("0.5"), Decimal("0.5"), Decimal("0.5")]
    assert ents[1].flags == ["fractional_share_cash_in_lieu"] and ents[0].flags == []


def test_consolidation_can_leave_holder_with_zero_whole_shares():
    ents = compute_entitlements(notice(action_type="stock_split", ratio_new=1, ratio_old=10), HOLDERS)
    assert ents[2].new_shares == 0 and ents[2].fractional_shares == Decimal("0.1")


def test_name_change_has_no_cash_or_shares():
    ents = compute_entitlements(notice(action_type="name_change", new_name="Maple Group"), HOLDERS)
    s = summarize(ents)
    assert (s.total_cash, s.total_new_shares) == (Decimal("0"), 0)


def test_summary_totals():
    s = summarize(compute_entitlements(notice(action_type="cash_dividend", amount_per_share="1"), HOLDERS))
    assert (s.holders, s.total_shares, s.total_cash) == (4, 509, Decimal("509.00"))


def test_self_check_passes_for_consistent_results():
    n = notice(action_type="stock_split", ratio_new=3, ratio_old=2)
    assert self_check(n, "Maple Leaf Rail Corp.", compute_entitlements(n, HOLDERS)) == []


def test_self_check_tolerates_legal_name_suffixes():
    n = notice(action_type="cash_dividend", amount_per_share="1", issuer_name="Maple Leaf Rail Corporation")
    assert self_check(n, "Maple Leaf Rail Corp.", compute_entitlements(n, HOLDERS)) == []


def test_self_check_flags_issuer_mismatch():
    n = notice(action_type="cash_dividend", amount_per_share="1", issuer_name="Glacier Bank of Canada")
    problems = self_check(n, "Maple Leaf Rail Corp.", compute_entitlements(n, HOLDERS))
    assert any("does not match registry" in p for p in problems)


def test_self_check_flags_tampered_cash_total():
    n = notice(action_type="cash_dividend", amount_per_share="1")
    ents = compute_entitlements(n, HOLDERS)
    ents[0].cash_amount += Decimal("5")
    assert any("Cash total" in p for p in self_check(n, "Maple Leaf Rail Corp.", ents))


def test_self_check_flags_no_holders():
    n = notice(action_type="cash_dividend", amount_per_share="1")
    assert "No holders of record on the record date" in self_check(n, "Maple Leaf Rail Corp.", [])
