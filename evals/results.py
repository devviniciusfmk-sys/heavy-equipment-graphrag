"""Versioned evaluation artifact shared by the runner and report renderer."""
from typing import Literal

from pydantic import BaseModel, Field

from equip.schemas import Answer, Mode

from .caseset import Split
from .graders import Grade

MODES: tuple[Mode, ...] = ("text", "graph", "hybrid")


class Observation(BaseModel):
    grade: Grade
    ranked_sections: list[str]
    answer: Answer


class Run(BaseModel):
    version: Literal[1] = 1
    backend: Literal["fixture", "integrated"]
    factory: str | None = None
    text_policy: Literal["verified", "first_section"] = "verified"
    split: Split
    timestamp: str
    commit: str
    machine: str
    cases_sha256: str
    round: int | None
    observations: list[Observation]
    latency_ms: dict[Mode, list[float]] = Field(default_factory=dict)
