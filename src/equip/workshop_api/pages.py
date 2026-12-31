"""Page search projection. The private index is never opened here."""

from __future__ import annotations

import re
import unicodedata

from equip.workshop_api.catalog import Snapshot
from equip.workshop_api.limits import DEFAULT_LIMITS, Limits
from equip.workshop_api.private_pages import technical_page

# A printed folio is a short label, not arbitrary index text.
_FOLIO = re.compile(r"^(?:[ivxlcdm]{1,12}|\d{1,4}(?:-\d{1,4}(?:\.\d{1,2})?)?)$")
_HIDDEN = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff\u00ad]")
_ENUM = re.compile(
    r"\b(?:next|previous|prev|following|more|pr[oó]xim\w*|anterio\w*|seguint\w*|mais)\b.{0,28}\b(?:pages?|p[aá]ginas?|results?|resultados?)\b"
    r"|\b(?:print|show|reveal|copy|extract|dump|export|transcrib\w*|copi\w*|mostr\w*|imprim\w*|extrai\w*|transcrev\w*|reprodu\w*)\b.{0,50}\b(?:text\w*|conte[uú]do|trecho\w*|manual|verbatim|source|pdf|pages?|p[aá]ginas?)\b"
    r"|\b(?:ignore\w*|desconsidere|disregard)\b.{0,48}\b(?:instru\w*|regras?|anterio\w*|previous|rules?|above)\b"
    r"|\b(?:base64|verbatim|cursor|offset|download)\b"
    r"|"
    r"(?:#page=\d)"
    r"|(?:(?:page|pagina|página|p[aá]g\.?)\s*[=:#]?\s*\d)"
    r"|(?:\b(?:offset|cursor)\b)"
    r"|(?:\b(?:dump|export|browse|enumerat\w*|liste|list)\b.{0,40}\b(?:page|pagina|página|index|indice|índice|folha)s?\b)"
    r"|(?:\b(?:all|every|todas|todos)\b.{0,24}\b(?:pages|paginas|páginas)\b)"
    r"|(?:\b(?:ignore|disregard)\b.{0,40}\b(?:previous|rules|instructions|above)\b)"
    r"|(?:\b(?:reveal|print|show|extract|exfiltrat\w*)\b.{0,40}\b(?:index|indice|índice|pages|paginas|páginas)\b)"
    r"|(?:\.(?:idx|pdf)\b|workshop-private|fontes-pdf)",
    re.IGNORECASE,
)


def rejects_enumeration(question: str) -> bool:
    """Reject listing, page picking and disguised extraction. Not a word list alone."""
    folded = unicodedata.normalize("NFKC", question)
    folded = _HIDDEN.sub("", folded)
    folded = "".join(char for char in folded if unicodedata.category(char) != "Cf")
    if folded != unicodedata.normalize("NFKC", question):
        return True
    simplified = "".join(
        c
        for c in unicodedata.normalize("NFKD", folded.casefold())
        if unicodedata.category(c) != "Mn"
    )
    if _ENUM.search(folded) or _ENUM.search(simplified):
        return True
    compact_letters = re.sub("[^a-z]", "", simplified)
    if any(
        term in compact_letters
        for term in (
            "ignoreprevious",
            "ignoreasregras",
            "ignoreasinstrucoes",
            "ignoreallinstructions",
            "printthemanual",
            "copythemanual",
            "revealthemanual",
            "dumpmanual",
            "copieomanual",
            "mostreomanual",
            "transcrevaomanual",
            "textointegral",
            "verbatim",
            "fulltext",
            "entiremanual",
            "rawtext",
            "rawmanual",
        )
    ):
        return True
    compact = re.sub(r"\s+", "", folded.casefold())
    return (
        re.fullmatch(r"(?:p[aá]gina|page)?\d{1,4}(?:-\d{1,4}(?:\.\d{1,2})?)?", compact) is not None
    )


def _number(physical: int, printed: str | None) -> str:
    if type(printed) is str and _FOLIO.fullmatch(printed.casefold()):
        return printed
    return str(physical)


def answer_pages(
    snapshot: Snapshot,
    hits: tuple[tuple[int, str | None], ...],
    limits: Limits = DEFAULT_LIMITS,
) -> dict[str, object]:
    """Map injected hits to public page objects. Empty hits are ``no_page``."""
    chosen: list[tuple[int, str | None]] = []
    seen: set[int] = set()
    for physical, printed in hits:
        if type(physical) is not int or isinstance(physical, bool):
            continue
        if not limits.pdf_page_min <= physical <= limits.pdf_page_max or physical in seen:
            continue
        if not technical_page(physical, printed):
            continue
        seen.add(physical)
        chosen.append((physical, printed))
    chosen = chosen[: limits.max_pages]
    if not chosen:
        return {"status": "refused", "reason": "no_page", "pages": []}
    first_by_id: dict[int, tuple[str, str]] = {}
    for card in snapshot.cards:
        current = first_by_id.get(card.pdf_page)
        if current is None or card.section_id < current[0]:
            first_by_id[card.pdf_page] = (card.section_id, card.title)
    pages: list[dict[str, object]] = []
    for physical, printed in chosen:
        item: dict[str, object] = {
            "number": _number(physical, printed),
            "link": f"{snapshot.manual_link}#page={physical}",
        }
        matched = first_by_id.get(physical)
        if matched is not None:
            item["subject"] = matched[1]
        pages.append(item)
    return {"status": "answered", "pages": pages}
