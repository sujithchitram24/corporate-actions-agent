"""Two notice parsers with the same interface.

* RuleParser   - regex based, offline and deterministic. Used in tests, CI and as a baseline in evals.
* ClaudeParser - Claude with structured outputs, validated against NoticeFields.
"""

from __future__ import annotations

import os
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from pydantic import BaseModel, Field, ValidationError

from .models import ActionType, NoticeFields


class ParseError(Exception):
    """The notice could not be turned into valid NoticeFields."""

    retryable = True


class UnsupportedNotice(ParseError):
    """The text is not a supported corporate action. Retrying will not help."""

    retryable = False


class NoticeParser(Protocol):
    name: str

    def parse(self, text: str, feedback: str | None = None) -> NoticeFields: ...


_DATE = r"([A-Z][a-z]+ \d{1,2}, \d{4}|\d{4}-\d{2}-\d{2})"


def _to_date(raw: str) -> date:
    for fmt in ("%B %d, %Y", "%Y-%m-%d", "%b %d, %Y"):
        try:
            return datetime.strptime(raw.strip(), fmt).date()
        except ValueError:
            continue
    raise ParseError(f"Unrecognised date {raw!r}")


class RuleParser:
    name = "rules"

    def parse(self, text: str, feedback: str | None = None) -> NoticeFields:
        flat = " ".join(text.split())
        ticker = re.search(r"\((?:TSX|TSXV|NYSE|NASDAQ)\s*:\s*([A-Z.]{1,6})\)", flat)
        issuer = re.search(r"^\s*([A-Z][\w&.,' -]+?)\s*\((?:TSX|TSXV|NYSE|NASDAQ)", flat)
        record = re.search(r"record (?:date )?(?:of |on |at the close of business on )?" + _DATE, flat, re.I)
        payment = re.search(r"(?:payable|paid|effective)(?: on)? " + _DATE, flat, re.I)
        if not (ticker and issuer and record):
            raise ParseError("Missing ticker, issuer or record date")

        fields: dict[str, object] = {
            "issuer_name": issuer.group(1).strip(" ,"),
            "ticker": ticker.group(1).replace(".", ""),
            "record_date": _to_date(record.group(1)),
            "payment_date": _to_date(payment.group(1)) if payment else None,
        }
        split = re.search(r"(\d+)[- ]for[- ](\d+)\s+(?:share |stock |reverse )?(?:split|consolidation)", flat, re.I)
        dividend = re.search(
            r"dividend of (?:US\$|C?\$|USD |CAD )?(\d+(?:\.\d+)?)\s*(?:per|a) (?:common )?share", flat, re.I
        )
        rename = re.search(
            r"change (?:its|the company's) name to ([A-Z][\w&.,' -]+?)"
            r"(?:[,;]| effective|(?<!Ltd)(?<!Inc)(?<!Corp)(?<!Co)\.(?:\s|$))",
            flat,
        )

        if split:
            fields |= {
                "action_type": ActionType.STOCK_SPLIT,
                "ratio_new": int(split.group(1)),
                "ratio_old": int(split.group(2)),
            }
        elif dividend:
            fields |= {
                "action_type": ActionType.CASH_DIVIDEND,
                "amount_per_share": Decimal(dividend.group(1)),
                "currency": "USD" if "US$" in flat or "USD" in flat else "CAD",
            }
        elif rename:
            fields |= {"action_type": ActionType.NAME_CHANGE, "new_name": rename.group(1).strip()}
        else:
            raise UnsupportedNotice("Not a supported corporate action (dividend, split or name change)")
        try:
            return NoticeFields.model_validate(fields)
        except ValidationError as exc:
            raise ParseError(str(exc)) from exc


SYSTEM_PROMPT = """You extract structured data from corporate-action notices issued by public companies \
to a transfer agent. Fill every field the notice states and leave the others null. Use the issuer name \
and ticker exactly as written. Dates are ISO (YYYY-MM-DD). For an N-for-M split, ratio_new is N and \
ratio_old is M (a 1-for-10 consolidation is ratio_new=1, ratio_old=10). Never compute entitlements; \
only extract what the notice says, and never invent a value the notice does not state. If the text is \
not a cash dividend, stock split, share consolidation or name change, set is_supported_action to false. \
If the notice is ambiguous, extract your best reading - a separate validation step and a human reviewer \
check every result."""


class _Extraction(BaseModel):
    """Flat, JSON-friendly schema sent to Claude. Validated into NoticeFields afterwards."""

    is_supported_action: bool = Field(
        description="False if the text is not a cash dividend, stock split/consolidation or name change"
    )
    action_type: ActionType | None = None
    issuer_name: str | None = None
    ticker: str | None = None
    record_date: str | None = Field(default=None, description="YYYY-MM-DD, null if the notice does not state it")
    payment_date: str | None = Field(default=None, description="YYYY-MM-DD")
    amount_per_share: str | None = Field(default=None, description="Decimal string, e.g. 0.425")
    currency: str | None = None
    ratio_new: int | None = None
    ratio_old: int | None = None
    new_name: str | None = None


class ClaudeParser:
    name = "claude"

    def __init__(self, model: str | None = None) -> None:
        import anthropic  # imported lazily so the offline path needs no credentials

        self._anthropic = anthropic
        self._client = anthropic.Anthropic()
        self._model = model or os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")

    def parse(self, text: str, feedback: str | None = None) -> NoticeFields:
        content = f"<notice>\n{text}\n</notice>"
        if feedback:
            content += f"\n\nYour previous extraction failed validation: {feedback}\nFix it."
        try:
            response = self._client.messages.parse(
                model=self._model,
                max_tokens=4000,
                system=SYSTEM_PROMPT,
                output_config={"effort": "low"},
                messages=[{"role": "user", "content": content}],
                output_format=_Extraction,
            )
        except self._anthropic.APIConnectionError as exc:
            raise ParseError(f"Could not reach the Claude API: {exc}") from exc
        except self._anthropic.APIStatusError as exc:
            raise ParseError(f"Claude API error {exc.status_code}: {exc.message}") from exc
        if response.stop_reason == "refusal":
            raise ParseError("Model declined to process this notice")
        if response.parsed_output is None:
            raise ParseError(f"No structured output (stop_reason={response.stop_reason})")
        extraction = response.parsed_output
        if not extraction.is_supported_action:
            raise UnsupportedNotice("Not a supported corporate action (dividend, split or name change)")
        try:
            return NoticeFields.model_validate(extraction.model_dump(exclude={"is_supported_action"}))
        except ValidationError as exc:
            raise ParseError(str(exc)) from exc


def make_parser(kind: str | None = None) -> NoticeParser:
    kind = kind or os.environ.get("CA_PARSER", "rules")
    if kind == "claude":
        return ClaudeParser()
    if kind == "rules":
        return RuleParser()
    raise ValueError(f"Unknown parser {kind!r}; use 'rules' or 'claude'")
