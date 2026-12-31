"""Fixed limits for the demo API. One process, no shared counter across workers."""

from dataclasses import dataclass

MEMORY_CEILING_BYTES = 256 * 1024 * 1024
DAY_ZONE = "America/Sao_Paulo"


@dataclass(frozen=True, slots=True)
class Limits:
    """In-process caps. A rejected flood does not grow the stored integers."""

    max_body_bytes: int = 2048
    max_question_chars: int = 300
    per_visitor: int = 40
    aggregate: int = 400
    max_in_flight: int = 2
    deadline_s: float = 2.0
    max_visitors: int = 512
    max_pages: int = 5
    pdf_page_min: int = 1
    pdf_page_max: int = 776
    max_model_chars: int = 40
    serial_max: int = 2_147_483_647


DEFAULT_LIMITS = Limits()
