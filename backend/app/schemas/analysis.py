import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AnalysisCreate(BaseModel):
    resume_id: uuid.UUID
    job_title: str | None = Field(default=None, max_length=255)
    job_description: str = Field(min_length=50, max_length=10000)


class AnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    resume_id: uuid.UUID
    job_title: str | None
    job_description: str
    overall_score: float
    breakdown: dict
    recommendations: dict | None
    created_at: datetime


class AnalysisSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    resume_id: uuid.UUID
    job_title: str | None
    overall_score: float
    created_at: datetime
