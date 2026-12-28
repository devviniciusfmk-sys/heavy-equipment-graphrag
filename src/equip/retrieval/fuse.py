from typing import Literal

from equip.schemas import SectionHit


def fuse(
    sections: dict[str, SectionHit], keyword: list[str], vector: list[str]
) -> list[SectionHit]:
    hits: dict[str, SectionHit] = {}
    ranks: list[tuple[Literal["keyword", "vector"], list[str]]] = [
        ("keyword", keyword),
        ("vector", vector),
    ]
    for method, ranking in ranks:
        for rank, key in enumerate(dict.fromkeys(ranking), 1):
            if key not in sections:
                continue
            hit = hits.setdefault(key, sections[key].model_copy(deep=True))
            hit.score += 1 / (60 + rank)
            hit.found_by.append(method)
    return sorted(hits.values(), key=lambda hit: (-hit.score, hit.section_id))[:5]
