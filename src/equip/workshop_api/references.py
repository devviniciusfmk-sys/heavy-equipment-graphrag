"""Select the supported regulation or related incident reports from ordinary questions."""

from __future__ import annotations

import re

from equip.workshop_api.catalog import Case

_LOCKOUT = re.compile(
    r"\b(?:bloqueios?|lockouts?|lock out|tagouts?|tag out|loto|consignacao|"
    r"block(?:ing)? against|bloque\w* contra|isola\w* (?:a |da )?energia|energy isolation)\b"
)
_WORK = re.compile(
    r"\b(?:repair\w*|maintenan\w*|servic\w*|fix\w*|adjustments?|tests?|mechanics?|"
    r"conser\w*|repar\w*|manutenc\w*|servico\w*|ajuste\w*|testes?|mecanico\w*|"
    r"work|worksite|trabalho|machin\w*|equipment|loader|dozer|maquina\w*|equipamento\w*|carregadeira|trator|"
    r"mine|miner\w*|mining|minas?|oficina|shop|workshop|raised|suspens\w*)\b"
)
_RULE = re.compile(
    r"\b(?:rules?|regulations?|requirements?|standard|law|safety|cfr|"
    r"normas?|regras?|exig\w*|requisitos?|lei|seguranca)\b"
)
_ISOLATE = re.compile(
    r"\b(?:block|blocked|blocking|shut (?:off|down)|turn off|switch off|power off|power down|"
    r"disconnect|secure|de energiz\w*|isolate|prevent movement|lock|chock\w*|"
    r"bloquear|bloquead\w*|deslig\w*|desenergiz\w*|travar|imobiliz\w*|calcar|isolar)\b"
)
_INCIDENT = re.compile(
    r"\b(?:accidents?|acidentes?|incidents?|incidentes?|fatalit\w*|fatal|fatais|"
    r"deaths?|killed|died|crushed|run over|morte\w*|morreu|morre\w*|matou|"
    r"esmagad\w*|atropel\w*|investigators?|investigacao|investigadores?)\b"
)
_UNRELATED = re.compile(
    r"\b(?:account|password|login|conta bancaria|conta de|senha|celular|phone|computer|computador|"
    r"card|cartao|network|rede social|screen|tela|bank|banco|security code|traffic|"
    r"transito|estrada|road accident|highway|car|cars|airplane|aviao|aereo|voo|"
    r"flight|hospital|sports?|futebol|football|esporte|police|policia|"
    r"insurance|seguro de carro|nuclear|boat|navio|software|windows|internet)\b"
)


def asks_standard(q: str) -> bool:
    if "56 14105" in q:
        return True
    if _UNRELATED.search(q):
        return False
    return bool(_LOCKOUT.search(q) or (_WORK.search(q) and (_RULE.search(q) or _ISOLATE.search(q))))


def incident_keys(q: str) -> set[str]:
    """Use the actual incident's equipment and event, with narrow matches first."""

    def has(expr: str) -> bool:
        return bool(re.search(r"\b(?:" + expr + r")\b", q))

    loader = has(r"loaders?|carregadeiras?|pa carregadeira")
    if has(r"counter ?weights?|contrapesos?|contra pesos?"):
        if has(r"excavator\w*|escavadeira\w*"):
            return {"excavator_counterweight"}
        if loader:
            return {"loader_counterweight"}
        return {"excavator_counterweight", "loader_counterweight"}
    if has(r"tires?|tyres?|pneus?"):
        return {"loader_tire"}
    if has(r"skid ?steer\w*|mini ?carregadeira\w*|lift arms?|bracos?"):
        return {"skid_steer_lift"}
    if has(r"dozers?|bulldozers?|tractor\w*|trator\w*|tratores|lamina|blade"):
        return {"dozer_motion"}
    if has(r"raised|lifted|jacked|suspended|erguid\w*|suspens\w*|levantad\w*|elevad\w*"):
        return {"raised_loader"}
    if has(r"roll\w*|slope|chock\w*|inclina\w*|calco\w*|rampa|engine|motor"):
        return {"loader_roll"}
    if loader:
        return {"loader_roll", "raised_loader", "loader_tire", "loader_counterweight"}
    if has(r"excavator\w*|escavadeira\w*"):
        return {"excavator_counterweight"}
    return set()


def reports(q: str, available: tuple[Case, ...]) -> list[Case] | None:
    """None indicates no request. An empty list means no supported match."""
    if _UNRELATED.search(q):
        return None
    explicit = bool(re.search(r"\bmsha\b", q))
    accident = bool(_INCIDENT.search(q))
    if not (accident or explicit or re.search(r"\b(?:casos?|cases?)\b", q)):
        return None
    keys = incident_keys(q)
    if keys:
        return [case for case in available if case.hazard in keys]
    broad = bool(re.search(r"\b(?:all|seven|sete|todos|todas|reports?|relatorios?)\b", q))
    calendar = re.search(r"\b(?:19|20)\d{2}\b", q)
    if q == "msha" or (explicit and broad) or (calendar and (explicit or accident)):
        return list(available)
    if accident and (
        _WORK.search(q)
        or _LOCKOUT.search(q)
        or re.fullmatch(
            r"(?:(?:show|list|cite|ver|mostrar|relatos? de|exemplos? de|tell me about) )?(?:acidentes?|accidents?|incidents?|incidentes?|fatalities)(?: reports?| fatais)?",
            q,
        )
    ):
        return list(available)
    return []


_MONTHS = (
    "january janeiro jan",
    "february fevereiro feb fev",
    "march marco mar",
    "april abril apr abr",
    "may maio mai",
    "june junho jun",
    "july julho jul",
    "august agosto aug ago",
    "september setembro sep sept set",
    "october outubro oct out",
    "november novembro nov",
    "december dezembro dec dez",
)


def dated_reports(q: str, raw: str, cases: list[Case], language: str) -> list[Case]:
    """Intersect explicit calendar constraints. Never substitute a nearby date."""
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", q))
    months: set[int] = set()
    days: set[int] = set()
    for i, names in enumerate(_MONTHS, 1):
        for name in names.split():
            # Avoid reading English expressions like "two years ago" as dates.
            if language == "en" and name in {"ago", "set", "out"}:
                continue
            if name == "may" and re.search(r"\bmay (?:i|we|you|have|be)\b", q):
                continue
            match = re.search(rf"\b{name}\b", q)
            if not match:
                continue
            months.add(i)
            before = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? (?:de )?$", q[: match.start()])
            after = re.match(r" (\d{1,2})(?:st|nd|rd|th)?\b", q[match.end() :])
            for day in (before, after):
                if day:
                    days.add(int(day[1]))
    for match in re.finditer(r"\b(\d{4})[-/](\d{1,2})(?:[-/](\d{1,2}))?\b", raw):
        years.add(match[1])
        months.add(int(match[2]))
        if match[3]:
            days.add(int(match[3]))
    for match in re.finditer(r"\b(?:(\d{1,2})[-/])?(\d{1,2})[-/](\d{4})\b", raw):
        years.add(match[3])
        first = match[1]
        if first is None:
            months.add(int(match[2]))
        elif language == "pt":
            days.add(int(first))
            months.add(int(match[2]))
        else:
            months.add(int(first))
            days.add(int(match[2]))
    if len(years) > 1 or len(months) > 1 or len(days) > 1:
        return []
    return [
        case
        for case in cases
        if (not years or case.date[:4] in years)
        and (not months or int(case.date[5:7]) in months)
        and (not days or int(case.date[8:]) in days)
    ]
