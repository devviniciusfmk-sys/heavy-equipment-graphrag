"""Field report and training card contracts."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints

Decision = Literal["verified", "rejected"]
Identifier = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=250, pattern=r"^[^\x00-\x1f\x7f]+$"
    ),
]


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: Identifier
    serial: int = Field(ge=1, le=2_147_483_647, strict=True)
    symptom_id: Identifier
    cause_id: Identifier
    procedure_id: Identifier
    fixed: StrictBool
    note: str = Field(max_length=1000, pattern=r"^[^\x00]*$")


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Decision


class Receipt(BaseModel):
    id: UUID
    status: Literal["pending", "verified", "rejected"]
    reviewed_by: str | None
    reviewed_at: datetime | None


class TrainingCard(BaseModel):
    id: UUID
    model: str
    serial: int
    symptom_id: str
    cause_id: str
    procedure_id: str
    sources: list[str]

    def markdown(self) -> str:
        # Indented blocks keep source labels and machine identifiers literal in Markdown.
        fields = [
            ("Machine", f"{self.model} / {self.serial}"),
            ("Symptom", self.symptom_id),
            ("Cause", self.cause_id),
            ("Procedure", self.procedure_id),
            ("Source sections", "\n".join(self.sources)),
        ]
        parts = [f"# Verified repair {self.id}"]
        for label, value in fields:
            parts.append(
                f"## {label}\n\n" + "\n".join("    " + line for line in value.splitlines())
            )
        return "\n\n".join(parts) + "\n"
