"""Group request/response schemas."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.customer import CustomerOut


class GroupCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    created_date: date
    capacity_min: int = Field(default=30, ge=1, le=1000)
    capacity_max: int = Field(default=100, ge=1, le=1000)
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _validate_capacity(self):
        if self.capacity_min > self.capacity_max:
            raise ValueError("capacity_min cannot exceed capacity_max")
        return self


class GroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    status: str | None = Field(default=None, pattern="^(active|inactive)$")
    capacity_min: int | None = Field(default=None, ge=1, le=1000)
    capacity_max: int | None = Field(default=None, ge=1, le=1000)
    notes: str | None = Field(default=None, max_length=2000)


class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    group_id: str
    name: str
    created_date: date
    status: str
    capacity_min: int
    capacity_max: int
    notes: str | None
    created_at: datetime


class GroupList(BaseModel):
    items: list[GroupOut]
    total: int


class MemberAdd(BaseModel):
    customer_id: str
    notes: str | None = Field(default=None, max_length=500)


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    group_id: str
    customer_id: str
    joined_at: datetime
    left_at: datetime | None
    is_active: bool
    notes: str | None


class MemberList(BaseModel):
    items: list[MemberOut]
    total: int
    customers: dict[str, CustomerOut] = {}


class GroupSummary(BaseModel):
    group_id: str
    name: str
    active_members: int
    historical_members: int
    capacity_max: int
    active_loan_count: int | None = None
    outstanding_amount: str | None = None
