"""Loan scheme + loan request/response schemas. Money is Decimal; output as 2-dp strings."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.interest_engine import money_str

ALLOCATION_POLICIES = ("oldest_first", "current_first", "future_allocate", "manual")


class LoanSchemeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    interest_method: str = Field(default="flat", pattern="^(flat|reducing_balance)$")
    weekly_interest_rate: Decimal = Field(default=Decimal("0"), ge=Decimal("0"), le=Decimal("100"))
    duration_weeks: int = Field(default=12, ge=1, le=520)
    min_amount: Decimal | None = Field(default=None, ge=Decimal("0"))
    max_amount: Decimal | None = Field(default=None, ge=Decimal("0"))
    allocation_policy: str = Field(
        default="oldest_first", pattern="^(oldest_first|current_first|future_allocate|manual)$"
    )
    late_fee_enabled: bool = Field(default=False)
    late_fee_amount: Decimal | None = Field(default=None, ge=Decimal("0"))
    grace_period_days: int = Field(default=0, ge=0, le=365)

    @model_validator(mode="after")
    def _amount_bounds(self):
        if (
            self.min_amount is not None
            and self.max_amount is not None
            and self.min_amount > self.max_amount
        ):
            raise ValueError("min_amount cannot exceed max_amount")
        return self


class LoanSchemeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    interest_method: str | None = Field(default=None, pattern="^(flat|reducing_balance)$")
    weekly_interest_rate: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    duration_weeks: int | None = Field(default=None, ge=1, le=520)
    min_amount: Decimal | None = Field(default=None, ge=Decimal("0"))
    max_amount: Decimal | None = Field(default=None, ge=Decimal("0"))
    allocation_policy: str | None = Field(
        default=None, pattern="^(oldest_first|current_first|future_allocate|manual)$"
    )
    late_fee_enabled: bool | None = Field(default=None)
    late_fee_amount: Decimal | None = Field(default=None, ge=Decimal("0"))
    grace_period_days: int | None = Field(default=None, ge=0, le=365)
    status: str | None = Field(default=None, pattern="^(active|inactive)$")


class LoanSchemeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scheme_id: str
    name: str
    description: str | None
    interest_method: str
    weekly_interest_rate: str
    duration_weeks: int
    min_amount: str | None
    max_amount: str | None
    allocation_policy: str
    late_fee_enabled: bool
    late_fee_amount: str | None
    grace_period_days: int
    status: str
    created_at: datetime

    @field_validator("weekly_interest_rate", mode="before")
    @classmethod
    def _rate(cls, v):
        return format(Decimal(v).quantize(Decimal("0.0001")), "f") if v is not None else None

    @field_validator("min_amount", "max_amount", "late_fee_amount", mode="before")
    @classmethod
    def _money(cls, v):
        return money_str(Decimal(v)) if v is not None else None


class LoanSchemeList(BaseModel):
    items: list[LoanSchemeOut]
    total: int


class LoanCreate(BaseModel):
    customer_id: str
    scheme_id: str
    principal_amount: Decimal = Field(gt=Decimal("0"), le=Decimal("999999999999.99"))
    group_id: str | None = Field(default=None)
    duration_weeks: int | None = Field(default=None, ge=1, le=520)
    disbursement_date: date
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("principal_amount")
    @classmethod
    def _finite(cls, v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("principal_amount must be finite")
        return v


class LoanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    loan_id: str
    customer_id: str
    group_id: str | None
    scheme_id: str
    principal_amount: str
    interest_method: str
    weekly_interest_rate: str
    duration_weeks: int
    allocation_policy: str
    total_interest: str
    total_payable: str
    amount_paid: str
    outstanding_amount: str
    advance_balance: str
    disbursement_date: date
    status: str
    notes: str | None
    created_at: datetime

    @field_validator(
        "principal_amount",
        "total_interest",
        "total_payable",
        "amount_paid",
        "outstanding_amount",
        "advance_balance",
        mode="before",
    )
    @classmethod
    def _money(cls, v):
        return money_str(Decimal(v)) if v is not None else None

    @field_validator("weekly_interest_rate", mode="before")
    @classmethod
    def _rate(cls, v):
        return format(Decimal(v).quantize(Decimal("0.0001")), "f") if v is not None else None


class LoanList(BaseModel):
    items: list[LoanOut]
    total: int
    skip: int
    limit: int


class LoanInstallmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    loan_id: str
    installment_number: int
    due_date: date
    principal_amount: str
    interest_amount: str
    total_amount: str
    paid_amount: str
    outstanding_amount: str
    status: str

    @field_validator(
        "principal_amount",
        "interest_amount",
        "total_amount",
        "paid_amount",
        "outstanding_amount",
        mode="before",
    )
    @classmethod
    def _money(cls, v):
        return money_str(Decimal(v)) if v is not None else None


class LoanScheduleOut(BaseModel):
    loan_id: str
    duration_weeks: int
    total_payable: str
    installments: list[LoanInstallmentOut]
