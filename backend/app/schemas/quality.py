from typing import Literal

from pydantic import BaseModel


class Finding(BaseModel):
    ok: bool
    text: str


class QualityCategory(BaseModel):
    key: str
    title: str
    score: int
    max: int
    applicable: bool
    status: Literal["good", "warn", "bad", "not_applicable"]
    findings: list[Finding]


class Strength(BaseModel):
    category: str
    text: str


class Improvement(BaseModel):
    category: str
    text: str


class QualityStats(BaseModel):
    words: int
    bullets: int
    sections: list[str]


class TimelineItem(BaseModel):
    kind: Literal["experience", "education"]
    label: str
    start: str
    end: str
    months: int
    ongoing: bool


class Gap(BaseModel):
    start: str
    end: str
    months: int


class Timeline(BaseModel):
    items: list[TimelineItem]
    gaps: list[Gap]


class Points(BaseModel):
    earned: int
    possible: int


class QualityReport(BaseModel):
    score: float
    points: Points
    categories: list[QualityCategory]
    strengths: list[Strength]
    improvements: list[Improvement]
    stats: QualityStats
    timeline: Timeline
