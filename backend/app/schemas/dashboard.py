import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DashboardStats(BaseModel):
    analyses_count: int
    resumes_count: int
    average_score: float | None
    best_score: float | None
    recommendations_count: int


class LatestAnalysis(BaseModel):
    id: uuid.UUID
    job_title: str | None
    resume_filename: str
    overall_score: float
    skill_coverage: float | None
    semantic_score: float
    matched_count: int
    required_count: int
    missing_skills: list[str]
    potential_gain: float | None
    created_at: datetime


class TrendPoint(BaseModel):
    id: uuid.UUID
    label: str
    score: float
    created_at: datetime


class SkillDemand(BaseModel):
    skill: str
    have: int
    missing: int


class MissingSkill(BaseModel):
    skill: str
    count: int


class ResumePerformance(BaseModel):
    resume_id: uuid.UUID
    filename: str
    analyses_count: int
    average_score: float | None


class AnalysisRow(BaseModel):
    id: uuid.UUID
    job_title: str | None
    resume_id: uuid.UUID
    resume_filename: str
    overall_score: float
    skill_coverage: float | None
    matched_count: int
    required_count: int
    matched_skills: list[str]
    missing_count: int
    has_recommendations: bool
    created_at: datetime


class ActivityItem(BaseModel):
    kind: Literal["analysis", "resume"]
    title: str
    detail: str | None
    at: datetime


class ApplicationPipeline(BaseModel):
    total: int
    by_status: dict[str, int]


class DashboardRead(BaseModel):
    stats: DashboardStats
    latest: LatestAnalysis | None
    trend: list[TrendPoint]
    top_required_skills: list[SkillDemand]
    top_missing_skills: list[MissingSkill]
    resume_performance: list[ResumePerformance]
    analyses: list[AnalysisRow]
    recent_activity: list[ActivityItem]
    applications: ApplicationPipeline
