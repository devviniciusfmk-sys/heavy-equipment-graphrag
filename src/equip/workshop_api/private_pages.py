"""Read-only M9 search. Only the operator chooses the private root."""

from __future__ import annotations

import hashlib
import os
import re
import stat
import unicodedata
from collections.abc import Callable
from importlib.abc import InspectLoader
from pathlib import Path
from types import ModuleType
from typing import Any

Hits = tuple[tuple[int, str | None], ...]
Search = Callable[[str], Hits]
_LOCATOR = Path(__file__).resolve().parents[3] / "scripts" / "workshop_locator.py"
_PIN = "8eeb3ee3a14a4577b025ac963ced337bbbd7d743822e5e8128ca9170270e90c9"
# Metadata-only search never reads page contents. Treat browsing commands as no hits
# even if called outside the request validator.
_BROWSE = re.compile(
    r"\b(?:page[s]?|pagina[s]?|next|prev(?:ious)?|offset|cursor|list|liste|listar|"
    r"export\w*|download\w*|extract\w*|extrai\w*|imprim\w*|dump|ignore\w*|"
    r"verbatim|transcri\w*|copi\w*|enumera\w*|reprodu\w*|snippet\w*|"
    r"trecho\w*|base64|prompt|instructions?|instrucoes)\b"
)
_FILLER = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "do",
        "does",
        "for",
        "how",
        "i",
        "in",
        "is",
        "it",
        "of",
        "on",
        "the",
        "to",
        "what",
        "when",
        "where",
        "which",
        "with",
        "o",
        "os",
        "as",
        "de",
        "em",
        "que",
        "onde",
        "qual",
        "como",
        "para",
        "sobre",
        "do",
        "da",
        "dos",
        "das",
        "m9",
        "ace",
        "manual",
    ]
)
_TERMS = {
    "motor": "engine",
    "motores": "engine",
    "esteira": "track",
    "esteiras": "track",
    "ajustador": "adjuster",
    "cilindro": "cylinder",
    "hidraulico": "hydraulic",
    "hidraulica": "hydraulic",
    "bomba": "pump",
    "oleo": "oil",
    "filtro": "filter",
    "tensao": "tension",
    "tanque": "tank",
    "vazamento": "leak",
    "valvula": "valve",
}


def _terms(question: str, omit: re.Pattern[str]) -> set[str]:
    if type(question) is not str or not 0 < len(question) <= 300:
        return set()
    folded = unicodedata.normalize("NFKD", question.casefold())
    text = "".join(c for c in folded if unicodedata.category(c) not in {"Mn", "Cf"})
    if _BROWSE.search(text) or omit.search(text):
        return set()
    words = set(re.findall(r"\w+", text)) - _FILLER
    if len(words) > 8 or any(not re.fullmatch("[a-z]{2,40}", w) for w in words):
        return set()
    return {_TERMS.get(w, w) for w in words}


class _VerifiedReader(InspectLoader):
    """Import only the bytes already checked against the pinned digest."""

    def __init__(self, source: bytes) -> None:
        self.source = source

    def get_source(self, fullname: str) -> str:
        return self.source.decode("utf-8")


def _reader() -> dict[str, Any]:
    """Load the pinned local reader from the verified bytes without reopening the file."""
    fd = os.open(_LOCATOR, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as src:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Invalid reader")
        source = src.read(65537)
    if len(source) > 65536 or hashlib.sha256(source).hexdigest() != _PIN:
        raise ValueError("Invalid reader")
    module = ModuleType("_workshop_reader")
    module.__file__ = str(_LOCATOR)
    _VerifiedReader(source).exec_module(module)
    lib = vars(module)
    # The reader enforces this cap on the opened file descriptor before reading data.
    lib["MAX_INDEX"] = 2 * 1024**2
    return lib


# The pinned -20-1 index stores membership, not counts or page text.
# Technical chapters 2 to 4 only. Chapter 1 is introductory. Also exclude
# the troubleshooting directory and chapter navigation inside those chapters.
def technical_page(physical: int, printed: str | None) -> bool:
    return (
        62 <= physical <= 754
        and physical not in {62, 112, 360}
        and not 235 <= physical <= 238
        and (printed is None or bool(re.fullmatch(r"[234]-[0-9]+(?:\.[0-9]+)?", printed)))
    )


_CONTEXT = {
    "engine": "diesel compression starter coolant idle starting fuel exhaust battery speed",
    "track": "adjuster sprocket shoe tension roadwheel cylinder thrown",
    "hydraulic": "cylinder accumulator valve pump reservoir pressure hose",
    "oil": "level leak plug breather filter drain pressure",
    "pump": "hydraulic compensating pressure connections leakage",
    "electrical": "voltage circuit wire switch connector battery",
}
_DIAGNOSTIC = "malfunction symptom troubleshooting corrective test check inspect repair"


def _ranked(
    index: tuple[list[str | None], dict[bytes, int], bytes], lib: dict[str, Any], terms: set[str]
) -> Hits:
    _, postings, salt = index
    related = {w for t in terms for w in _CONTEXT.get(t, "").split()} - terms
    weights = {w: 2 for w in _DIAGNOSTIC.split() if w not in terms}
    weights.update({w: 3 for w in related})
    clues = [
        (postings.get(lib["term_key"](salt, word), 0), weight) for word, weight in weights.items()
    ]
    ranked = []
    for hit in lib["locate"](index, terms):
        page, label = hit["pdf_page"], hit["printed_page"]
        if technical_page(page, label):
            bit = 1 << (page - 1)
            score = sum(weight for mask, weight in clues if mask & bit)
            ranked.append((score, page, label))
    ranked.sort(key=lambda row: (-row[0], row[1]))
    return tuple((page, label) for _, page, label in ranked[:5])


def load_search() -> Search | None:
    """Open the existing operator-owned index once at startup, never create or download."""
    root = os.environ.get("WORKSHOP_PRIVATE_ROOT")
    if not root:
        return None
    try:
        lib = _reader()
        private = lib["private_root"](root)
        if private.is_relative_to(_LOCATOR.parents[1]):
            return None
        with lib["cache_directory"](private, False, True) as fd:
            index = lib["load"](fd)
        omit = lib["OMIT"]
    except (
        OSError,
        ValueError,
        TypeError,
        LookupError,
        MemoryError,
        RuntimeError,
        ImportError,
        SyntaxError,
    ):
        return None

    def search(question: str) -> Hits:
        terms = _terms(question, omit)
        if not terms:
            return ()
        return _ranked(index, lib, terms)

    return search
