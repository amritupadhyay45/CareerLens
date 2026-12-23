from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Template = Literal["classic", "modern", "professional"]
BulletStatus = Literal["optimized", "kept_original", "edited"]


class _Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class Header(_Strict):
    name: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    links: list[str] = Field(default_factory=list, max_length=5)


class Bullet(_Strict):
    text: str = Field(min_length=1, max_length=500)
    original: str | None = Field(default=None, max_length=800)
    status: BulletStatus = "optimized"
    new_terms: list[str] = Field(default_factory=list, max_length=8)


class ExperienceEntry(_Strict):
    title: str = Field(max_length=150)
    organization: str = Field(default="", max_length=150)
    dates: str = Field(default="", max_length=60)
    bullets: list[Bullet] = Field(default_factory=list, max_length=12)


class ProjectEntry(_Strict):
    name: str = Field(max_length=150)
    technologies: str = Field(default="", max_length=250)
    bullets: list[Bullet] = Field(default_factory=list, max_length=12)


class EducationEntry(_Strict):
    degree: str = Field(max_length=200)
    institution: str = Field(default="", max_length=200)
    dates: str = Field(default="", max_length=60)
    details: str = Field(default="", max_length=200)


class OptimizedContent(_Strict):
    header: Header = Field(default_factory=Header)
    summary: str = Field(default="", max_length=1000)
    summary_new_terms: list[str] = Field(default_factory=list, max_length=8)
    skills: list[str] = Field(default_factory=list, max_length=40)
    experience: list[ExperienceEntry] = Field(default_factory=list, max_length=12)
    projects: list[ProjectEntry] = Field(default_factory=list, max_length=12)
    education: list[EducationEntry] = Field(default_factory=list, max_length=8)
    certifications: list[str] = Field(default_factory=list, max_length=12)


class OptimizeReport(BaseModel):
    notes: list[str]
    dropped: int
    reverted: int
    flagged: int


class OptimizedRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    template: Template
    content: OptimizedContent
    report: OptimizeReport
    edited: bool
    created_at: datetime
    updated_at: datetime


class OptimizedSave(BaseModel):
    content: OptimizedContent
    template: Template


class PdfRequest(BaseModel):
    content: OptimizedContent
    template: Template


class DraftBullet(BaseModel):
    text: str = Field(max_length=800)
    source_quote: str = Field(max_length=800)


class DraftExperience(BaseModel):
    title: str = Field(max_length=300)
    organization: str = Field(default="", max_length=300)
    dates: str = Field(default="", max_length=100)
    bullets: list[DraftBullet] = Field(default_factory=list, max_length=20)


class DraftProject(BaseModel):
    name: str = Field(max_length=300)
    technologies: str = Field(default="", max_length=400)
    bullets: list[DraftBullet] = Field(default_factory=list, max_length=20)


class DraftEducation(BaseModel):
    degree: str = Field(max_length=300)
    institution: str = Field(default="", max_length=300)
    dates: str = Field(default="", max_length=100)
    details: str = Field(default="", max_length=300)


class OptimizerDraft(BaseModel):
    summary: str = Field(default="", max_length=1500)
    skills: list[str] = Field(default_factory=list, max_length=60)
    experience: list[DraftExperience] = Field(default_factory=list, max_length=20)
    projects: list[DraftProject] = Field(default_factory=list, max_length=20)
    education: list[DraftEducation] = Field(default_factory=list, max_length=12)
    certifications: list[str] = Field(default_factory=list, max_length=20)
