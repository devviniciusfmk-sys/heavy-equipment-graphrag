"""Ask and answer shapes. An ask may use machine_model, serial_number and clearance in place of the nested machine."""
from typing import Literal, Protocol
from pydantic import BaseModel, Field, field_validator, model_validator

CONTRACT_VERSION = "3"

Route = Literal["lookup", "diagnose", "parts"]
Mode = Literal["text", "graph", "hybrid"]
Confidence = Literal["high", "medium", "low"]
RefusalReason = Literal[
    "missing_model", "missing_serial", "unknown_machine", "no_evidence",
    "out_of_scope", "conflicting_sources", "unsafe_request", "failed_verification",
    "needs_lockout_confirmation",
]


_SERIAL_MAX = 2_147_483_647


def _strict_bool(value: object) -> bool:
    """A real boolean. The string ``true`` and the number ``1`` are not one."""
    if isinstance(value, bool):
        return value
    raise ValueError("lockout_confirmed must be a boolean")


def _positive_serial(value: object) -> int | None:
    # A bool is an int, int() drops a fraction, and PostgreSQL stores this as int4.
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        number = value
    elif isinstance(value, str) and value.isascii() and value.isdigit():
        number = int(value)
    else:
        number = None
    if number is None or number < 1 or number > _SERIAL_MAX:
        raise ValueError("serial must be a positive whole number")
    return number


class Machine(BaseModel):
    model: str | None = None
    serial: int | None = Field(default=None, ge=1)

    @field_validator("serial", mode="before")
    @classmethod
    def _whole_serial(cls, value: object) -> int | None:
        return _positive_serial(value)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    machine: Machine = Machine()
    mode: Mode = "hybrid"
    # The caller declares the lockout for this question only. The text is never read as this flag.
    lockout_confirmed: bool = False
    # An ask may pass machine_model, serial_number and clearance instead of the nested machine.
    clearance: list[str] | None = Field(default=None, exclude=True)

    @field_validator("lockout_confirmed", mode="before")
    @classmethod
    def _boolean_lockout(cls, value: object) -> bool:
        return _strict_bool(value)

    @model_validator(mode="before")
    @classmethod
    def _paired_fields(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        if "machine_model" not in data and "serial_number" not in data:
            return data
        raw = dict(data)
        model_name = raw.pop("machine_model", None)
        serial_raw = raw.pop("serial_number", None)
        machine = raw.get("machine")
        if isinstance(machine, Machine):
            fields = machine.model_dump()
        elif isinstance(machine, dict):
            fields = dict(machine)
        elif machine is None:
            fields = {}
        else:
            return raw
        if model_name is not None and not fields.get("model"):
            fields["model"] = model_name
        if serial_raw is not None:
            parsed = _positive_serial(serial_raw)
            if fields.get("serial") is None:
                fields["serial"] = parsed
        raw["machine"] = fields
        return raw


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

    @property
    def refused(self) -> bool:
        return self.status == "refused"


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
