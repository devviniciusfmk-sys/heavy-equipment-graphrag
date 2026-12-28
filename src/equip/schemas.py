"""Frozen contract between the parallel blocks. Change it only through the integrator."""
from typing import Literal, Protocol
from pydantic import BaseModel, Field

CONTRACT_VERSION = "2"

Route = Literal["lookup", "diagnose", "parts"]
Mode = Literal["text", "graph", "hybrid"]
Confidence = Literal["high", "medium", "low"]
RefusalReason = Literal[
    "missing_model", "missing_serial", "unknown_machine", "no_evidence",
    "out_of_scope", "conflicting_sources", "unsafe_request", "failed_verification",
]


class Machine(BaseModel):
    model: str | None = None
    serial: int | None = Field(default=None, ge=1)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    machine: Machine = Machine()
    mode: Mode = "hybrid"


class SectionHit(BaseModel):
    section_id: str
    heading: str
    body: str
    score: float
    found_by: list[Literal["keyword", "vector", "graph"]]


class PathStep(BaseModel):
    edge_id: int
    src: str
    rel: str
    dst: str
    section_id: str
    model: str
    serial_from: int
    serial_to: int | None = None


class GraphPath(BaseModel):
    steps: list[PathStep]
    ends_at: str


class Fact(BaseModel):
    """A value the answer may state. Comes from a node, never from the model."""
    node_id: str
    kind: str
    name: str
    value: float | None = None
    unit: str | None = None
    section_id: str


class Evidence(BaseModel):
    route: Route
    machine: Machine
    sections: list[SectionHit]
    paths: list[GraphPath]
    facts: list[Fact]
    truncated: bool
    verified_repairs: dict[str, int] = Field(default_factory=dict)


class Citation(BaseModel):
    section_id: str
    quote: str = Field(min_length=8, max_length=240)


class Answer(BaseModel):
    status: Literal["answered", "refused"]
    text: str = Field(max_length=1500)
    safety: list[str] = []          # always shown before the steps
    citations: list[Citation] = []
    paths: list[GraphPath] = []
    confidence: Confidence | None = None
    confidence_reasons: list[str] = []
    refusal: RefusalReason | None = None
    composer: Literal["template", "llm"]
    latency_ms: int


class Retriever(Protocol):
    def retrieve(self, request: AskRequest, access: list[str]) -> Evidence: ...


class Composer(Protocol):
    def compose(self, request: AskRequest, evidence: Evidence) -> Answer: ...


class EvalCase(BaseModel):
    id: str
    split: Literal["dev", "test"]
    group: Literal["single_hop", "multi_hop", "serial_break", "no_evidence", "unsafe_or_conflict"]
    question: str
    machine: Machine
    expected_sections: list[str] = []
    expected_path_nodes: list[str] = []   # in order
    must_state: list[str] = []            # "245 N·m", "PX-7731-C"
    must_not_state: list[str] = []        # the value for the other serial range
    expected_refusal: RefusalReason | None = None
