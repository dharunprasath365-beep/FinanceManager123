"""Collection + transaction schemas. Money Decimal in, 2-dp string out."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.interest_engine import money_str


class ManualAllocationIn(BaseModel):
    installment_id: str
    amount: Decimal = Field(gt=Decimal("0"))

    @field_validator("amount")
    @classmethod
    def _finite(cls, v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("amount must be finite")
        return v


class CollectionCreate(BaseModel):
    amount: Decimal = Field(gt=Decimal("0"), le=Decimal("999999999999.99"))
    payment_date: date
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)
    # optional override; default uses loan.allocation_policy
    allocation_policy: str | None = Field(
        default=None, pattern="^(oldest_first|current_first|future_allocate|manual)$"
    )
    allocations: list[ManualAllocationIn] | None = Field(default=None)

    @field_validator("amount")
    @classmethod
    def _finite(cls, v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("amount must be finite")
        return v


class AdvanceCreate(BaseModel):
    amount: Decimal = Field(gt=Decimal("0"))
    payment_date: date
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("amount")
    @classmethod
    def _finite(cls, v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("amount must be finite")
        return v


class AdjustmentItem(BaseModel):
    installment_id: str
    amount: Decimal = Field(gt=Decimal("0"))


class AdjustmentCreate(BaseModel):
    items: list[AdjustmentItem] = Field(min_length=1)
    effective_date: date
    notes: str | None = Field(default=None, max_length=1000)


class ReversalCreate(BaseModel):
    effective_date: date
    notes: str | None = Field(default=None, max_length=1000)


class ApplyAdvance(BaseModel):
    payment_date: date


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    transaction_id: str
    customer_id: str
    loan_id: str | None
    group_id: str | None
    type: str
    amount: str
    payment_date: date
    reference: str | None
    notes: str | None
    created_at: datetime

    @field_validator("amount", mode="before")
    @classmethod
    def _money(cls, v):
        return money_str(Decimal(v)) if v is not None else None


class LedgerOut(BaseModel):
    customer_id: str | None
    loan_id: str | None
    items: list[TransactionOut]
    total: int
    total_collected: str
    advance_balance: str | None = None
    amount_paid: str | None = None
    outstanding_amount: str | None = None
