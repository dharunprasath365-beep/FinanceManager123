"""Customer request/response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_PHONE_PATTERN = r"^(?:\+91)?[6-9]\d{9}$"
_PIN_PATTERN = r"^[1-9]\d{5}$"


class CustomerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    phone: str = Field(pattern=_PHONE_PATTERN)
    alt_phone: str | None = Field(default=None, pattern=_PHONE_PATTERN)
    address: str = Field(min_length=3, max_length=1000)
    city: str = Field(min_length=1, max_length=120)
    state: str = Field(min_length=1, max_length=120)
    pin_code: str = Field(pattern=_PIN_PATTERN)
    preferred_language: str = Field(default="en", pattern="^(en|ta)$")
    internal_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("full_name", "city", "state")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class CustomerUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    phone: str | None = Field(default=None, pattern=_PHONE_PATTERN)
    alt_phone: str | None = Field(default=None, pattern=_PHONE_PATTERN)
    address: str | None = Field(default=None, min_length=3, max_length=1000)
    city: str | None = Field(default=None, min_length=1, max_length=120)
    state: str | None = Field(default=None, min_length=1, max_length=120)
    pin_code: str | None = Field(default=None, pattern=_PIN_PATTERN)
    preferred_language: str | None = Field(default=None, pattern="^(en|ta)$")
    internal_notes: str | None = Field(default=None, max_length=2000)


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_id: str
    full_name: str
    phone: str
    alt_phone: str | None
    address: str
    city: str
    state: str
    pin_code: str
    preferred_language: str
    status: str
    internal_notes: str | None
    registered_at: datetime
    archived_at: datetime | None
    created_at: datetime


class CustomerList(BaseModel):
    items: list[CustomerOut]
    total: int
    skip: int
    limit: int


class CustomerSummary(BaseModel):
    customer_id: str
    kyc_status: str
    document_count: int
    photo_count: int
    # Populated by later stages; None means the module is not yet available.
    active_loan_count: int | None = None
    outstanding_amount: str | None = None
