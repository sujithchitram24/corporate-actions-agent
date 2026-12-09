"""ClaudeParser with the Anthropic client replaced by a stub: no network, no credentials."""

from types import SimpleNamespace

import anthropic
import httpx
import pytest
from ca_agent.models import ActionType
from ca_agent.parsing import ClaudeParser, ParseError, UnsupportedNotice, _Extraction

GOOD = _Extraction(
    is_supported_action=True,
    action_type=ActionType.CASH_DIVIDEND,
    issuer_name="Maple Leaf Rail Corp.",
    ticker="mapl",
    record_date="2027-01-15",
    payment_date="2027-02-01",
    amount_per_share="0.425",
    currency="CAD",
)


class StubMessages:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def make(monkeypatch, response=None, error=None):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    parser = ClaudeParser()
    stub = StubMessages(response, error)
    parser._client = SimpleNamespace(messages=stub)
    return parser, stub


def test_returns_validated_notice(monkeypatch):
    parser, stub = make(monkeypatch, SimpleNamespace(stop_reason="end_turn", parsed_output=GOOD))
    notice = parser.parse("notice text")
    assert notice.ticker == "MAPL" and str(notice.amount_per_share) == "0.425"
    call = stub.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_format"] is _Extraction
    assert "<notice>" in call["messages"][0]["content"]


def test_sends_validation_feedback_on_retry(monkeypatch):
    parser, stub = make(monkeypatch, SimpleNamespace(stop_reason="end_turn", parsed_output=GOOD))
    parser.parse("notice text", feedback="record_date missing")
    assert "record_date missing" in stub.calls[0]["messages"][0]["content"]


def test_refusal_becomes_parse_error(monkeypatch):
    parser, _ = make(monkeypatch, SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(ParseError, match="declined"):
        parser.parse("notice text")


def test_invalid_extraction_becomes_parse_error(monkeypatch):
    bad = GOOD.model_copy(update={"amount_per_share": None})  # dividend without an amount
    parser, _ = make(monkeypatch, SimpleNamespace(stop_reason="end_turn", parsed_output=bad))
    with pytest.raises(ParseError):
        parser.parse("notice text")


def test_unsupported_text_is_not_retried(monkeypatch):
    unsupported = _Extraction(is_supported_action=False)
    parser, _ = make(monkeypatch, SimpleNamespace(stop_reason="end_turn", parsed_output=unsupported))
    with pytest.raises(UnsupportedNotice) as info:
        parser.parse("CFO appointment")
    assert info.value.retryable is False


def test_api_errors_become_parse_errors(monkeypatch):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    err = anthropic.APIConnectionError(request=request)
    parser, _ = make(monkeypatch, error=err)
    with pytest.raises(ParseError, match="Could not reach"):
        parser.parse("notice text")
