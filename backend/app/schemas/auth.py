"""Authentication request/response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, TypeAdapter, field_validator


def validate_admin_password(value: str) -> str:
    if not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
        raise ValueError("Password must contain both letters and digits")
    return value


def validate_admin_email(value: str) -> str:
    return str(TypeAdapter(EmailStr).validate_python(value)).lower()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class OtpVerifyRequest(BaseModel):
    challenge_id: str = Field(min_length=36, max_length=36)
    code: str = Field(pattern=r"^\d{6}$")


class FirstAdminRegistrationRequest(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=64,
        pattern=r"^[A-Za-z0-9_.-]+$",
    )
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=12, max_length=256)

    @field_validator("username", "full_name")
    @classmethod
    def _trim_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("password")
    @classmethod
    def _require_mixed_characters(cls, value: str) -> str:
        return validate_admin_password(value)


class AdminRecoveryRequest(BaseModel):
    email: EmailStr
    new_password: str = Field(min_length=12, max_length=256)

    @field_validator("new_password")
    @classmethod
    def _require_mixed_characters(cls, value: str) -> str:
        return validate_admin_password(value)


class OtpChallengeResponse(BaseModel):
    challenge_id: str
    email: EmailStr
    expires_at: datetime


class OAuthLinkResponse(BaseModel):
    authorization_url: str


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    email: str
    full_name: str
    is_active: bool
    last_login_at: datetime | None


class LoginResponse(BaseModel):
    admin: AdminOut
    csrf_token: str
    expires_at: datetime


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=12, max_length=256)

    @field_validator("new_password")
    @classmethod
    def _require_mixed_characters(cls, value: str) -> str:
        return validate_admin_password(value)
