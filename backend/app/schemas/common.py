"""Schemas shared across API modules."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    database: str
    environment: str
    version: str
    timestamp: datetime = Field(description="UTC timestamp of the check")
