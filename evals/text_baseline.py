"""Extract a literal answer from the first keyword hit for offline scoring only."""

import re

from equip.answer import refusal
from equip.answer._text import PART_CODE_RE
from equip.schemas import Answer, AskRequest, Citation, Composer, Evidence, SectionHit

from .graders import QUANTITY

_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_PART = re.compile(r"\b(?:parts?|kits?|supersed\w*|replacement)\b", re.IGNORECASE)
_TOOL = re.compile(r"\b(?:tools?|wrench|puller|driver|gauge)\b", re.IGNORECASE)


def _extract(question: str, body: str) -> list[str]:
    """Take the first matching sentence per requested type, in document order."""
    kind = refusal.asked_kind(question)
    want_part = bool(_PART.search(question) or PART_CODE_RE.search(question.upper()))
    want_tool = bool(_TOOL.search(question))
    want_value = bool(
        kind or refusal.asks_for_spec(question) or re.search(r"\btight\b", question, re.IGNORECASE)
    )
    if not (want_value or want_part or want_tool):
        want_value = want_part = want_tool = True

    selected = []
    for sentence in _SENTENCE.split(body.strip()):
        if not 8 <= len(sentence) <= 240:
            continue
        matched = False
        if want_value and any(
            (kind is None or (kind == "pressure") == (m[2].casefold() == "kpa"))
            and not sentence[m.end():].startswith(("/", "·", "⋅"))
            for m in QUANTITY.finditer(sentence)
        ):
            matched = True
            want_value = False
        if want_part and PART_CODE_RE.search(sentence):
            matched = True
            want_part = False
        if want_tool and _TOOL.search(sentence):
            matched = True
            want_tool = False
        if matched:
            selected.append(sentence)
    return selected


def _asked_code_in(sentence: str, codes: list[str]) -> bool:
    """True when a token of the sentence is the asked code, not a longer one."""
    from equip.answer.scope import compact

    targets = {compact(code) for code in codes if compact(code)}
    if not targets:
        return False
    for token in re.findall(r"[A-Za-z0-9]+(?:[-./_=][A-Za-z0-9]+)*", sentence):
        if compact(token) in targets:
            return True
    return False


def first_section(request: AskRequest, hit: SectionHit | None) -> Answer:
    # No case key, route, graph, secondary hits or serial-based choice of sentence.
    if decision := refusal.early(request):
        return refusal.from_decision(decision)
    if request.machine.serial is None:
        return refusal.refused("missing_serial")
    if hit is None or "graph" in hit.found_by:
        return refusal.refused("no_evidence")
    quotes = _extract(request.question, hit.body)
    if not quotes:
        return refusal.refused("no_evidence")
    return Answer(
        status="answered",
        text="\n".join(quotes),
        citations=[Citation(section_id=hit.section_id, quote=q) for q in quotes],
        confidence="low",
        confidence_reasons=["Unverified extract from the first text hit, for evaluation only."],
        composer="template",
        latency_ms=0,
    )


class EvaluationComposer:
    """Use the same evaluation policy for the quality run and timed requests."""

    def __init__(self, verified: Composer) -> None:
        self.verified = verified

    def compose(self, request: AskRequest, evidence: Evidence) -> Answer:
        if request.mode == "text":
            from equip.answer import scope
            from equip.answer.known import settle

            request = refusal.normalized(request)
            # Same code check as the main composer, before a sentence is quoted.
            if request.machine.serial is not None:
                early = refusal.early(request)
                if early is None or early.reason == "out_of_scope":
                    unknown = scope.identifier_decision(request, evidence)
                    if unknown is not None:
                        return refusal.from_decision(unknown)
            hit = evidence.sections[0] if evidence.sections else None
            answer = first_section(request, hit)
            kept = {
                "unsafe_request",
                "missing_serial",
                "missing_model",
                "out_of_scope",
                "unknown_machine",
            }
            bound = False
            if hit is not None and answer.refusal not in kept:
                from equip.answer._text import quantities
                from equip.answer.known import linked_sentences, names_other_part
                from equip.answer.scope import question_codes

                linked = linked_sentences(
                    request.question, hit.heading, hit.body, question_codes(request)
                )
                if linked is None or (
                    not linked
                    and answer.status == "answered"
                    and names_other_part(answer.text, request.question)
                ):
                    # Two values for one part, or a sentence that names another part.
                    answer = refusal.refused("no_evidence")
                    bound = True
                elif linked:
                    quoted = "\n".join(linked)
                    # Do not turn a valueless extract into an answer.
                    if not (answer.refusal == "no_evidence" and not quantities(quoted)):
                        answer = answer.model_copy(
                            update={
                                "status": "answered",
                                "refusal": None,
                                "text": quoted,
                                "citations": [
                                    Citation(section_id=hit.section_id, quote=quote)
                                    for quote in linked
                                ],
                                "paths": [],
                            }
                        )
                        bound = True
                # No link and no other part. Keep the first sentence only when the
                # heading still names the asked part: the published serial mistake
                # (20/20). A generic heading does not lend its number. This stays
                # in the evaluator. The product composer is not changed for it.
                else:
                    from equip.answer.known import _subject_words, _word_forms, tokens

                    covered: set[str] = set()
                    for word in tokens(hit.heading):
                        covered |= _word_forms(word)
                    named = any(
                        _word_forms(word) & covered for word in _subject_words(request.question)
                    )
                    # A generic heading does not lend its number. The sentence
                    # stays when it itself carries the asked code. PX-1001 does
                    # not match inside PX-10010. The product composer is unchanged.
                    if not named and not _asked_code_in(answer.text, question_codes(request)):
                        answer = refusal.refused("no_evidence")
                        bound = True
            if answer.refusal == "no_evidence" or bound:
                return settle(request, evidence, answer)
            return answer
        return self.verified.compose(request, evidence)
