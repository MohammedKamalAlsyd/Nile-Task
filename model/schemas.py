"""Pydantic response schemas and shared constants for ELLIPSE RQ #1 scoring."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

DEFAULT_MODEL = "gemini-3.5-flash-lite"

Condition = Literal["full", "names_only", "shuffled"]
CONDITIONS: tuple[Condition, ...] = ("full", "names_only", "shuffled")
CRITERIA: tuple[str, ...] = (
    "cohesion",
    "syntax",
    "vocabulary",
    "phraseology",
    "grammar",
    "conventions",
)


class CriterionAssessment(BaseModel):
    score: float
    confidence: float
    quote: str
    justification: str


class EssayEvaluation(BaseModel):
    cohesion: CriterionAssessment
    syntax: CriterionAssessment
    vocabulary: CriterionAssessment
    phraseology: CriterionAssessment
    grammar: CriterionAssessment
    conventions: CriterionAssessment
