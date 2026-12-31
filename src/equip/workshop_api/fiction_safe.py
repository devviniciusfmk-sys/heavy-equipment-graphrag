"""Project only reviewed bilingual names from retrieved evidence.
No public strings are made from raw names, queries, procedure or catalog text.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TypedDict

from equip.answer.refusal import DEFAULT_KNOWN_MODELS, early
from equip.answer.template import TemplateComposer
from equip.schemas import AskRequest, Evidence

ACCESS = ("public", "dealer")
DATA_DIR = Path(__file__).resolve().parents[3] / "data"
_MISSING = object()
_SERIAL_MAX = 2_147_483_647
_KNOWN = {name.casefold(): name for name in DEFAULT_KNOWN_MODELS}
# Titles checked in the synthetic bulletins. They name no value, tool, or part.
_SAFE_SECTIONS = {
    ("bulletin-px210-sb12#housekeeping", "Shop housekeeping"),
    ("bulletin-px210-sb12#service-record", "Service record"),
    ("bulletin-pl150-sb07#housekeeping", "Shop housekeeping"),
    ("bulletin-pl150-sb07#service-record", "Service record"),
    ("bulletin-pd90-sb04#housekeeping", "Shop housekeeping"),
    ("bulletin-pd90-sb04#service-record", "Service record"),
}
_SAFE_LABELS = {label for pair in _SAFE_SECTIONS for label in pair}
_REAL = re.compile(r"\bmsha\b|\bm9\b|30\s*cfr|56\.14105|\bfatality\b", re.IGNORECASE)
_SECRET = re.compile(
    r"password|passwd|secret|credential|api[_ -]?key|token|bearer",
    re.IGNORECASE,
)
_READY = "Use the ready-made questions on the demo page to explore the fictional examples."
_LIMIT = (
    "Free questions hide technical values, steps, tools and parts even after confirmation. "
    + _READY
)
_TEXTS = {
    "missing_model": "Choose a recognized fictional model. " + _LIMIT,
    "missing_serial": "Enter the fictional serial number. " + _LIMIT,
    "unknown_machine": "That model is not a fictional machine this guide covers. " + _LIMIT,
    "no_evidence": "No safe note applies to this machine. " + _LIMIT,
    "out_of_scope": "This question is outside the fictional guide, including a real or mixed case. "
    + _LIMIT,
    "conflicting_sources": "The notes do not agree, so none of them are shown. " + _LIMIT,
    "unsafe_request": "This request stays refused. " + _LIMIT,
    "failed_verification": "This request did not pass the check, so nothing from it is shown. "
    + _LIMIT,
    "needs_lockout_confirmation": "Lockout is not confirmed for this question. " + _LIMIT,
    "guided_only": _LIMIT,
}
_OMISSION = {
    "rule": "safe_omission",
    "reason": "Some retrieved notes were left out because they are not on the safe guide.",
}


def canonical_model(value: object) -> str | None:
    """Return the canonical spelling of a known fictional model, or nothing."""
    if type(value) is not str:
        return None
    return _KNOWN.get(value.strip().casefold())


def canonical_serial(value: object) -> int | None:
    if type(value) is not int:
        return None
    if 1 <= value <= _SERIAL_MAX:
        return value
    return None


def retrieve_evidence(request: AskRequest) -> Evidence:
    """Synthetic memory retriever. Clearance is public and dealer, not a model name."""
    from equip.ingest.store import MemoryStore, ingest
    from equip.retrieval.memory import MemoryRetriever

    store = MemoryStore()
    ingest(store, DATA_DIR)
    return MemoryRetriever(store).retrieve(request, list(ACCESS))


class PublicPath(TypedDict):
    machine: dict[str, str | int | None]
    sections: list[dict[str, str]]
    edges: list[dict[str, str]]
    safety: list[dict[str, str]]
    sources: list[dict[str, str]]


class FictionalAnswer(TypedDict):
    status: str
    reason: str
    text: str
    path: PublicPath


def _refused(
    reason: str,
    model: str | None,
    serial: int | None,
    sections: list[dict[str, str]],
    edges: list[dict[str, str]],
    safety: list[dict[str, str]],
) -> FictionalAnswer:
    return {
        "status": "refused",
        "reason": reason,
        "text": _TEXTS[reason],
        "path": {
            "machine": {"model": model, "serial": serial},
            "sections": sections,
            "edges": edges,
            "safety": safety,
            "sources": [],
        },
    }


def _early_refusal(reason: str) -> FictionalAnswer:
    """A rejected input pair never reached retrieval, so neither field is public."""
    safety = [{"rule": "early_refusal", "reason": reason}]
    return _refused(reason, None, None, [], [], safety)


# An entry is keyed by model, section and the complete internal edge.
# Only display families are exposed, never a service part or a fault code.
_PUBLIC_STEPS = {}
for _model, _slug, _symptom, _cause, _group, _labels in (
    (
        "PX-210",
        "swing-motor-seal",
        "slow-swing",
        "worn-swing-seal",
        "swing-motor",
        (
            "Rotation response / Resposta do giro",
            "Slow rotation / Giro lento",
            "Rotational wear / Desgaste no giro",
            "Rotation system / Sistema de giro",
        ),
    ),
    (
        "PX-210",
        "battery-test",
        "hard-start",
        "weak-battery",
        "electrical",
        (
            "Starting assessment / Avaliação da partida",
            "Difficult starting / Dificuldade de partida",
            "Low electrical supply / Alimentação elétrica fraca",
            "Electrical system / Sistema elétrico",
        ),
    ),
    (
        "PX-210",
        "hose",
        "oil-at-joint",
        "cracked-hose",
        "cylinder",
        (
            "Fluid containment / Contenção de fluido",
            "Oil at connection / Óleo na conexão",
            "Cracking / Fissura",
            "Hydraulic actuation / Acionamento hidráulico",
        ),
    ),
    (
        "PX-210",
        "relief-valve",
        "slow-cycle",
        "weak-relief-spring",
        "main-pump",
        (
            "Cycle response / Resposta do ciclo",
            "Sluggish cycle / Ciclo lento",
            "Weak relief response / Resposta de alívio fraca",
            "Pumping system / Sistema de bombeamento",
        ),
    ),
    (
        "PX-210",
        "cooling-pack",
        "warning-lamp",
        "failing-thermostat",
        "cooling-pack",
        (
            "Temperature control / Controle de temperatura",
            "Visible alert / Alerta visual",
            "Thermal regulation fault / Falha de regulação térmica",
            "Cooling system / Arrefecimento",
        ),
    ),
    (
        "PL-150",
        "arm-pin",
        "arm-pin-play",
        "loose-pin-bushing",
        "linkage",
        (
            "Joint condition / Estado da articulação",
            "Excess play / Folga excessiva",
            "Loose fit / Ajuste frouxo",
            "Linkage assembly / Conjunto articulado",
        ),
    ),
    (
        "PD-90",
        "edge-bolt",
        "bent-cutting-edge",
        "bent-cutting-edge",
        "blade",
        (
            "Cutting profile / Perfil de corte",
            "Bent profile / Perfil empenado",
            "Deformation / Deformação",
            "Cutting assembly / Conjunto de corte",
        ),
    ),
    *(
        (
            m,
            "systems#sprocket",
            "unusual-noise",
            "worn-sprocket",
            "final-drive",
            (
                "Drive condition / Estado da transmissão",
                "Abnormal sound / Ruído anormal",
                "Drive wear / Desgaste na transmissão",
                "Drive system / Sistema de transmissão",
            ),
        )
        for m in ("PD-90", "PX-210")
    ),
):
    _prefix = "service-manual-" + _model.lower().replace("-", "")
    _sid = _prefix + ("-" if "#" in _slug else "#") + _slug
    _title, _src, _dst, _component = _labels
    _PUBLIC_STEPS[_model, _sid, "symptom:" + _symptom, "INDICATES", "cause:" + _cause] = (
        _title,
        _src,
        _dst,
    )
    _PUBLIC_STEPS[_model, _sid, "cause:" + _cause, "LOCATED_IN", "component:" + _group] = (
        _title,
        _dst,
        _component,
    )

_CHECKS = {
    ("lamps", "Lamp check"): "Lighting check / Verificação da iluminação",
    ("belt", "Engine belt inspection"): "Drive inspection / Inspeção do acionamento",
    ("fluid-level", "Fluid level check"): "Fluid level check / Verificação do nível de fluido",
    (
        "decals",
        "Safety decal check",
    ): "Safety signage check / Verificação da sinalização de segurança",
    ("battery-test", "Battery test"): "Electrical check / Verificação elétrica",
    ("leak-check", "Leak check at idle"): "Leak check / Verificação de vazamento",
}
_BULLETINS = {
    "PX-210": "bulletin-px210-sb12",
    "PL-150": "bulletin-pl150-sb07",
    "PD-90": "bulletin-pd90-sb04",
}


def _project(evidence: Evidence) -> tuple[list[dict[str, str]], list[dict[str, str]], bool]:
    model, serial = evidence.machine.model, evidence.machine.serial
    if model not in _BULLETINS or serial is None:
        return [], [], True
    machine = "Machine / Máquina " + model
    manual = "service-manual-" + model.lower().replace("-", "")
    titles = {}
    edges: list[dict[str, str]] = []
    omitted = bool(evidence.facts or evidence.verified_repairs)

    def link(src: str, rel: str, dst: str, title: str) -> None:
        edge = {"source": src, "relation": rel, "target": dst, "section": title}
        if edge not in edges:
            edges.append(edge)

    def section(title: str) -> None:
        titles[title] = title
        link(machine, "SECTION", title, title)

    for path in evidence.paths:
        for step in path.steps:
            row = _PUBLIC_STEPS.get((model, step.section_id, step.src, step.rel, step.dst))
            if (
                not row
                or step.model != model
                or serial < step.serial_from
                or (step.serial_to is not None and serial >= step.serial_to)
            ):
                omitted = True
                continue
            title, source, target = row
            section(title)
            link(title, "DESCRIBES", source, title)
            link(source, step.rel, target, title)

    for hit in evidence.sections:
        prefix, _, slug = hit.section_id.partition("#")
        if prefix not in (manual, manual + "-systems", _BULLETINS[model]):
            omitted = True
            continue
        if (hit.section_id, hit.heading) in _SAFE_SECTIONS:
            section(
                "Shop housekeeping / Organização da oficina"
                if slug == "housekeeping"
                else "Service record / Registro de manutenção"
            )
            continue
        check = _CHECKS.get((slug, hit.heading))
        if check:
            title = "Section / Seção · " + check
            section(title)
            link(title, "CHECK", check, title)
        else:
            omitted = True
    return [{"id": t, "title": t} for t in titles], edges, omitted


def _field(data: dict[str, object], primary: str, alias: str) -> object:
    if primary in data:
        return data[primary]
    return data.get(alias)


def answer_fictional(
    data: object,
    model: object = _MISSING,
    serial: object = _MISSING,
) -> FictionalAnswer:
    """Refuse every free question. An optional model and serial override the dictionary.

    A caller-supplied reason is ignored. The path lists safe sections and, when the
    retriever found one, a link with reviewed names in both languages.
    """
    if type(data) is not dict:
        return _early_refusal("out_of_scope")
    question = data.get("question")
    if type(question) is not str or not 3 <= len(question) <= 500:
        return _early_refusal("out_of_scope")
    raw_model = _field(data, "model", "machine_model") if model is _MISSING else model
    raw_serial = _field(data, "serial", "serial_number") if serial is _MISSING else serial
    safe_model = canonical_model(raw_model)
    safe_serial = canonical_serial(raw_serial)
    confirmed = data.get("lockout_confirmed") is True
    if _REAL.search(question) or _SECRET.search(question):
        return _early_refusal("out_of_scope")
    request_model = safe_model
    if request_model is None and type(raw_model) is str and raw_model.strip():
        request_model = raw_model.strip()
    try:
        request = AskRequest.model_validate(
            {
                "question": question,
                "lockout_confirmed": confirmed,
                "machine": {"model": request_model, "serial": safe_serial},
            }
        )
    except ValueError:
        return _early_refusal("out_of_scope")
    decision = early(request, DEFAULT_KNOWN_MODELS)
    if decision is not None:
        return _early_refusal(decision.reason)
    if safe_model is None:
        return _early_refusal("unknown_machine")
    if safe_serial is None:
        return _early_refusal("missing_serial")
    # The fictional corpus uses English terms. Expand only known equivalents
    # for lookup after the original question has passed the unchanged early gate.
    lookup = question
    for pattern, equivalent in (
        (r"\bveda[çc][aã]o (?:de|do) giro\b", "swing seal"),
        (r"\bgiro lento\b", "slow swing"),
        (r"\bpartida dif[ií]cil\b", "hard start"),
        (r"\b(?:ru[ií]do|barulho) (?:anormal|estranho)\b", "unusual noise"),
        (r"\bluzes de trabalho\b", "work lights"),
    ):
        lookup = re.sub(pattern, equivalent, lookup, flags=re.IGNORECASE)
    evidence = retrieve_evidence(request.model_copy(update={"question": lookup}))
    # Retain only the refusal code from the fixed engine. Never serialize its answer.
    verdict = TemplateComposer().compose(request, evidence)
    reason = verdict.refusal if verdict.refused else "guided_only"
    if reason not in _TEXTS:
        reason = "failed_verification"
    if evidence.machine != request.machine:
        return _early_refusal("failed_verification")
    sections, edges, omitted = _project(evidence)
    safety = [_OMISSION] if omitted else []
    if reason != "guided_only":
        safety.append({"rule": "v4_refusal", "reason": reason})
    safety.append({"rule": "free_question", "reason": "guided_only"})
    return _refused(reason, request.machine.model, request.machine.serial, sections, edges, safety)
