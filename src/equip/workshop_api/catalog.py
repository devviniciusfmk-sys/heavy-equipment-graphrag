"""Load the sibling G1 package by path. Do not copy the catalog into this tree."""

from __future__ import annotations

import importlib.util
import re
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from urllib.parse import urlsplit

from equip.workshop_api.cards import TEXT

_CARD_HOST = "www.nsndepot.com"
_CASE_HOST = "www.msha.gov"
_RULE_HOST = "www.ecfr.gov"
_PAGE = re.compile(r"page=(\d+)$")


@dataclass(frozen=True, slots=True)
class Card:
    section_id: str
    topic: str
    title: str
    printed_page: str
    pdf_page: int
    link: str


@dataclass(frozen=True, slots=True)
class Case:
    hazard: str
    date: str
    cited_rule: str
    link: str
    en: str
    pt: str


@dataclass(frozen=True, slots=True)
class Standard:
    citation: str
    link: str
    scope_link: str
    en: str
    pt: str


@dataclass(frozen=True, slots=True)
class Snapshot:
    cards: tuple[Card, ...]
    cases: tuple[Case, ...]
    standard: Standard
    manual_link: str
    model: str | None = None


def g1_dir() -> Path:
    """Only the bundled projection is eligible."""
    here = Path(__file__).resolve()
    local = here.parents[1] / "workshop_sources"
    return local


def _module() -> ModuleType:
    path = g1_dir() / "_sources.py"
    spec = importlib.util.spec_from_file_location("_workshop_sources", path)
    if spec is None or spec.loader is None:
        raise ValueError("G1 sources unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _https(url: object, host: str) -> str:
    if type(url) is not str:
        raise ValueError("G1 link unavailable")
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != host or parts.username or parts.password:
        raise ValueError("G1 link unavailable")
    return url


def load_snapshot(module: ModuleType | None = None) -> Snapshot:
    """Read the pinned G1 projection. Fail if a card has no own-word line."""
    source = module or _module()
    rows = source.sections()
    catalog = source.catalog()
    if catalog is None:
        raise ValueError("G1 catalog unavailable")
    cards: list[Card] = []
    stems: set[str] = set()
    for row in rows:
        section_id = row["section_id"]
        if type(section_id) is not str or section_id not in TEXT:
            raise ValueError("G1 card unavailable")
        if row.get("origin") != "real" or row.get("released") is not False:
            raise ValueError("G1 card unavailable")
        if row.get("model") != "M9 ACE" or row.get("manual") != "TM 5-2350-262-20-1":
            raise ValueError("G1 card unavailable")
        pdf_page = row["pdf_page"]
        link = _https(row["source_url"], _CARD_HOST)
        if link != (
            "https://www.nsndepot.com/Files/library/TM/M9/TM-5-2350-262-20-1/"
            f"TM-5-2350-262-20-1.pdf#page={pdf_page}"
        ):
            raise ValueError("G1 manual unavailable")
        match = _PAGE.search(urlsplit(link).fragment)
        if type(pdf_page) is not int or match is None or int(match.group(1)) != pdf_page:
            raise ValueError("G1 card unavailable")
        printed = row["printed_page"]
        title = row["title"]
        topic = row["topic"]
        if type(printed) is not str or type(title) is not str or type(topic) is not str:
            raise ValueError("G1 card unavailable")
        cards.append(Card(section_id, topic, title, printed, pdf_page, link))
        stems.add(link.split("#", 1)[0])
    if len(cards) != 24 or len({card.section_id for card in cards}) != 24 or len(stems) != 1:
        raise ValueError("G1 card unavailable")
    if set(TEXT) != {card.section_id for card in cards}:
        raise ValueError("G1 card unavailable")
    standard_row = catalog["standard"]
    standard = Standard(
        citation=str(standard_row["id"]),
        link=_https(standard_row["url"], _RULE_HOST),
        scope_link=_https(standard_row["scope_url"], _RULE_HOST),
        en=str(standard_row["summary"]["en"]),
        pt=str(standard_row["summary"]["pt"]),
    )
    if standard.citation != "30 CFR 56.14105":
        raise ValueError("G1 rule unavailable")
    cases: list[Case] = []
    for row in catalog["cases"]:
        if row.get("origin") != "real":
            raise ValueError("G1 case unavailable")
        cases.append(
            Case(
                hazard=str(row["hazard"]),
                date=str(row["date"]),
                cited_rule=str(row["cited_rule"]),
                link=_https(row["url"], _CASE_HOST),
                en=str(row["summary"]["en"]),
                pt=str(row["summary"]["pt"]),
            )
        )
    if len(cases) != 7 or len({case.hazard for case in cases}) != 7:
        raise ValueError("G1 case unavailable")
    return Snapshot(tuple(cards), tuple(cases), standard, next(iter(stems)), rows[0]["model"])
