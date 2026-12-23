import uuid
from datetime import date, datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["saved", "applied", "interview", "offer", "rejected"]
STATUSES: tuple[str, ...] = ("saved", "applied", "interview", "offer", "rejected")
MAX_NOTES = 5000


def _clean_url(value: str | None) -> str | None:
    """Only absolute http(s) links are accepted; they are rendered as hyperlinks."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or " " in value:
        raise ValueError("Job link must start with http:// or https://")
    return value


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    company: str = Field(min_length=1, max_length=150)
    role_title: str = Field(min_length=1, max_length=150)
    status: Status = "saved"
    job_url: str | None = Field(default=None, max_length=500)
    notes: str = Field(default="", max_length=MAX_NOTES)
    applied_on: date | None = None
    analysis_id: uuid.UUID | None = None

    _url = field_validator("job_url")(_clean_url)


class ApplicationUpdate(BaseModel):
    """PATCH body: only the fields that are sent change. null clears optional fields."""

    model_config = ConfigDict(str_strip_whitespace=True)

    company: str | None = Field(default=None, min_length=1, max_length=150)
    role_title: str | None = Field(default=None, min_length=1, max_length=150)
    status: Status | None = None
    job_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=MAX_NOTES)
    applied_on: date | None = None
    analysis_id: uuid.UUID | None = None

    _url = field_validator("job_url")(_clean_url)

    @field_validator("company", "role_title", "status", "notes")
    @classmethod
    def _not_null(cls, value: object, info) -> object:  # noqa: ANN001
        if value is None:
            raise ValueError(f"{info.field_name} cannot be empty")
        return value


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company: str
    role_title: str
    status: Status
    job_url: str | None
    notes: str
    applied_on: date | None
    analysis_id: uuid.UUID | None
    analysis_title: str | None
    analysis_score: float | None
    status_changed_at: datetime
    created_at: datetime
    updated_at: datetime
