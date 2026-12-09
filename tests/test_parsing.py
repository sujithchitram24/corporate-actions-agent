from datetime import date
from decimal import Decimal

import pytest
from ca_agent.models import ActionType, NoticeFields
from ca_agent.parsing import ParseError, RuleParser, make_parser
from pydantic import ValidationError

from tests.conftest import CONSOLIDATION, DIVIDEND, NAME_CHANGE, SPLIT


def test_parses_cash_dividend(parser):
    n = parser.parse(DIVIDEND)
    assert n.action_type is ActionType.CASH_DIVIDEND
    assert (n.ticker, n.amount_per_share, n.currency) == ("MAPL", Decimal("0.425"), "CAD")
    assert (n.record_date, n.payment_date) == (date(2027, 1, 15), date(2027, 2, 1))
    assert n.issuer_name == "Maple Leaf Rail Corp."


def test_parses_split(parser):
    n = parser.parse(SPLIT)
    assert (n.action_type, n.ratio_new, n.ratio_old) == (ActionType.STOCK_SPLIT, 3, 2)


def test_parses_consolidation_as_reverse_split(parser):
    n = parser.parse(CONSOLIDATION)
    assert (n.ticker, n.ratio_new, n.ratio_old) == ("TIDE", 1, 10)


def test_parses_name_change(parser):
    n = parser.parse(NAME_CHANGE)
    assert n.action_type is ActionType.NAME_CHANGE
    assert n.new_name == "Prairie Harvest Group Ltd."


def test_usd_dividend_currency(parser):
    n = parser.parse(DIVIDEND.replace("$0.425", "US$0.10"))
    assert (n.amount_per_share, n.currency) == (Decimal("0.10"), "USD")


@pytest.mark.parametrize(
    "text",
    [
        "Totally unrelated press release about a new CEO appointment at a company.",
        DIVIDEND.replace("(TSX: MAPL)", ""),  # no ticker
        DIVIDEND.replace("of record at the close of business on January 15, 2027", "on file"),  # no record date
        DIVIDEND.replace("dividend of $0.425 per common share", "special distribution"),  # unknown action
    ],
)
def test_rejects_notices_it_cannot_read(parser, text):
    with pytest.raises(ParseError):
        parser.parse(text)


def test_rejects_payment_before_record_date(parser):
    with pytest.raises(ParseError):
        parser.parse(DIVIDEND.replace("February 1, 2027", "January 2, 2027"))


@pytest.mark.parametrize(
    "fields",
    [
        {"action_type": "cash_dividend", "amount_per_share": "-1"},
        {"action_type": "cash_dividend"},
        {"action_type": "stock_split", "ratio_new": 2, "ratio_old": 2},
        {"action_type": "stock_split", "ratio_new": 0, "ratio_old": 1},
        {"action_type": "name_change"},
    ],
)
def test_model_validation_rejects_inconsistent_fields(fields):
    base = {"issuer_name": "X Corp.", "ticker": "X", "record_date": "2027-01-15"}
    with pytest.raises(ValidationError):
        NoticeFields.model_validate(base | fields)


def test_ticker_is_normalised():
    n = NoticeFields.model_validate(
        {
            "action_type": "cash_dividend",
            "issuer_name": "X",
            "ticker": " mapl ",
            "record_date": "2027-01-15",
            "amount_per_share": "1",
        }
    )
    assert n.ticker == "MAPL"


def test_make_parser_defaults_to_rules(monkeypatch):
    monkeypatch.delenv("CA_PARSER", raising=False)
    assert isinstance(make_parser(), RuleParser)
    with pytest.raises(ValueError):
        make_parser("gpt")
