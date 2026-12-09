"""Data models shared by the agent, the API and the evals."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class ActionType(StrEnum):
    CASH_DIVIDEND = "cash_dividend"
    STOCK_SPLIT = "stock_split"  # also covers reverse splits (ratio_new < ratio_old)
    NAME_CHANGE = "name_change"


class NoticeFields(BaseModel):
    """What the agent extracts from a corporate-action notice."""

    action_type: ActionType
    issuer_name: str = Field(description="Issuer name exactly as written in the notice")
    ticker: str = Field(description="Ticker symbol, upper case, without exchange prefix")
    record_date: date
    payment_date: date | None = Field(default=None, description="Payment or effective date")
    amount_per_share: Decimal | None = Field(default=None, description="Cash per share, for cash dividends only")
    currency: str | None = Field(default=None, description="ISO currency code, e.g. CAD")
    ratio_new: int | None = Field(default=None, description="New shares in an N-for-M split (N)")
    ratio_old: int | None = Field(default=None, description="Old shares in an N-for-M split (M)")
    new_name: str | None = Field(default=None, description="New issuer name, for name changes only")

    @model_validator(mode="after")
    def _check_fields_for_type(self) -> NoticeFields:
        if self.action_type is ActionType.CASH_DIVIDEND:
            if self.amount_per_share is None or self.amount_per_share <= 0:
                raise ValueError("cash_dividend needs a positive amount_per_share")
        if self.action_type is ActionType.STOCK_SPLIT:
            if not self.ratio_new or not self.ratio_old or self.ratio_new <= 0 or self.ratio_old <= 0:
                raise ValueError("stock_split needs positive ratio_new and ratio_old")
            if self.ratio_new == self.ratio_old:
                raise ValueError("stock_split ratio must change the share count")
        if self.action_type is ActionType.NAME_CHANGE and not self.new_name:
            raise ValueError("name_change needs new_name")
        if self.payment_date and self.payment_date < self.record_date:
            raise ValueError("payment_date cannot be before record_date")
        self.ticker = self.ticker.strip().upper()
        return self


class Security(BaseModel):
    ticker: str
    issuer_name: str
    currency: str


class HolderPosition(BaseModel):
    holder_id: int
    name: str
    province: str
    shares: int


class Entitlement(BaseModel):
    holder_id: int
    name: str
    shares_held: int
    cash_amount: Decimal = Decimal("0.00")
    new_shares: int | None = None
    fractional_shares: Decimal = Decimal("0")
    flags: list[str] = Field(default_factory=list)


class Summary(BaseModel):
    holders: int
    total_shares: int
    total_cash: Decimal = Decimal("0.00")
    total_new_shares: int = 0
    fractional_holders: int = 0
