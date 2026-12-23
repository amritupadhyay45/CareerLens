from typing import Literal

from pydantic import BaseModel, Field


class Strength(BaseModel):
    title: str = Field(max_length=150)
    evidence_quote: str = Field(max_length=400)
    why_it_matters: str = Field(max_length=600)


class SkillGapExplanation(BaseModel):
    skill: str = Field(max_length=100)
    why_it_matters: str = Field(max_length=600)
    how_to_close_gap: str = Field(max_length=600)


class ResumeImprovement(BaseModel):
    section: str = Field(max_length=100)
    suggestion: str = Field(max_length=800)
    priority: Literal["high", "medium", "low"]


class Recommendations(BaseModel):
    overall_assessment: str = Field(max_length=1200)
    summary: str = Field(max_length=1200)
    strengths: list[Strength] = Field(max_length=8)
    skill_gap_explanations: list[SkillGapExplanation] = Field(max_length=10)
    resume_improvements: list[ResumeImprovement] = Field(max_length=10)
