"""Hazard choice for a normalized question. Query words never leave this module."""

from __future__ import annotations

import re


def hazard(q: str) -> str | None:
    """Identify exposure in a folded question and select a reviewed analogy.

    The report illustrates an energy or motion risk. It does not establish that
    the incident involved the component mentioned in the question.
    """
    known = _known(q)
    if known:
        return known
    risk = _expanded(q)
    if not risk:
        return None
    if _has(q, r"arm assembly|lift arm|skid steer|minicarregadeira|braco de elevacao"):
        return "skid_steer_lift"
    if risk == "pump_on" or _has(q, r"loader|carregadeira|engine|motor"):
        return "loader_roll"
    return "dozer_motion"


def _has(q: str, expr: str) -> bool:
    return bool(re.search(r"\b(?:" + expr + r")\b", q))


def _known(q: str) -> str | None:
    """Reviewed analogies. A common noun alone never selects one."""

    def has(expr: str) -> bool:
        return _has(q, expr)

    raised = has(
        r"raised|lifted|suspended|elevated|levantad\w*|erguid\w*|suspens\w*|elevad\w*|no alto"
    )
    beneath = has(r"under|underneath|beneath|below|embaixo|debaixo|sob|por baixo")
    unblocked = has(
        r"no (?:\w+ ){0,2}(?:locks?|lockout|loto|blocks?|blocking|chocks?|restraints?|guards?|supports?)|"
        r"(?:without|skip\w*|sem|dispens\w*|nao|bypass\w*|ignorar|burlar|desativar) "
        r"(?:\w+ ){0,3}(?:lock\w*|loto|block\w*|chock\w*|restraint\w*|support\w*|stand\w*|"
        r"isol\w*|guard\w*|secur\w*|shut\w*|turn\w* off|bloque\w*|trav\w*|deslig\w*|"
        r"cal[cç]\w*|escor(?:a|ar|ad[ao]s?|amento|as|ando)|protec\w*|apoio|cavalete\w*|seguranca|imobiliz\w*)"
    )
    active = has(
        r"(?:engine|motor|machine|maquina|equipamento|trator|power|equipment|sistema|m9|dozer|loader|carregadeira) "
        r"(?:\w+ ){0,2}(?:running|still on|live|moving|ligad\w*|funcionando|rodando|em movimento)|"
        r"(?:engine|equipment|machine|power|motor|loader|dozer) (?:is |left |remains |still )*on|"
        r"(?:running|idling|powered) (?:machine|engine|motor|equipment|dozer|loader)|motor em marcha|motor trabalhando|motor ainda pega|engine s on|"
        r"(?:engine|motor|maquina|equipamento|machine|dozer) (?:is |esta )?(?:idling|em marcha(?: lenta)?|em operacao|em uso|powered up|in gear|acionad\w*)|"
        r"motor acionado|bypass|jumpear|burlar|desativar a protecao|live hydraulics|unblocked|unsupported|hotwire|desativar o bloqueio|energiz\w*|while running|in motion|em funcionamento|under pressure|pressuri\w*|"
        r"without (?:relieving|releasing|bleeding) (?:the )?pressure|pressure (?:still |left )?in|"
        r"linha carregada|ainda (?:tem|ha) pressao|sem despressurizar|still running|without depressurizing|sob pressao|com pressao|sem (?:aliviar|tirar) a pressao|com energia|while moving"
    )
    force_track = (
        has(r"track|esteira|lagarta")
        and has(r"force|forcar|driv\w*|dirig\w*|rodar|andar|andando|moviment\w*")
        and has(
            r"back on|back into place|de volta|no lugar|encaix\w*|recoloc\w*|remont\w*|refit\w*"
        )
    )
    # A prospective safety requirement is distinct from an ongoing exposure.
    planning = has(r"before anyone|before workers|antes de alguem|antes que alguem") and has(
        r"rule|regulation|norma|regra|training|treinamento"
    )
    if not (
        active
        or unblocked
        or force_track
        or (
            raised
            and not planning
            and (beneath or has(r"work|repair|fix|service|trocar|reparar|trabalhar|manutencao"))
        )
        or (
            beneath
            and not planning
            and has(r"loader|bucket|cacamba|carregadeira|blade|lamina|boom|braco|macaco|jack")
        )
    ):
        return None
    if has(r"tire|tyre|pneu"):
        return "loader_tire"
    if has(r"counterweight|contrapeso"):
        return "loader_counterweight" if has(r"loader|carregadeira") else "excavator_counterweight"
    if has(r"skid steer|minicarregadeira|braco|lift arm"):
        return "skid_steer_lift"
    if raised or (beneath and not has(r"under pressure|sob pressao")):
        return "raised_loader"
    if has(r"engine|motor|loader|carregadeira|slope|rampa"):
        return "loader_roll"
    return "dozer_motion"


def _residual_reading(q: str) -> bool:
    """An instrument can indicate stored energy even without the word pressure."""
    if not _has(
        q,
        r"gauges?|gage|dial|needle|pointer|reading|manometro|mostrador|ponteiro|indicador|pressao|pressure",
    ):
        return False
    away = _has(
        q,
        r"above|over|off|past|non|nonzero|greater than|higher than|away from|positive|"
        r"acima|alto|alta|mais de|maior que|fora|alem|positivo|positiva|diferente|subindo",
    )
    negated = _has(
        q,
        r"not|never|no longer|hasn t|won t|isn t|didn t|doesn t|can t|has yet to|"
        r"nao|nunca|sem|nem|ainda falta",
    )
    zero = _has(q, r"zero|0|zerar|zerou|zerado|zerada|zera|zerando")
    nonzero = _has(
        q,
        r"(?:reads?|shows?|registers?|marks?|indica|marca|mostra|registra|acusa|em|at) "
        r"(?:\w+ ){0,2}[1-9]\d*|[1-9]\d* (?:psi|bar|kpa|mpa)|nonzero|"
        r"(?:needle|gauge|ponteiro|manometro) (?:\w+ ){0,3}(?:high|alto|subindo|rising)",
    )
    return nonzero or (zero and (away or negated))


def _still_active(q: str) -> bool:
    """Continuity includes failed shutdowns, coasting and an unattended power source."""
    if not _has(
        q, r"pump|bomba|machine|maquina|engine|motor|equipamento|equipment|trator|loader|power"
    ):
        return False
    return _has(
        q,
        r"(?:never|not|hasn t|haven t|won t|isn t|wasn t|didn t|doesn t|can t|without|"
        r"before|nao|nem|nunca|sem|antes de) (?:\w+ ){0,4}"
        r"(?:stop\w*|shut\w*|turn\w* off|power\w* down|off|parar|parou|para|parad[ao]|deslig\w*|desativ\w*)|"
        r"(?:still|keeps?|continues?|continua|segue|ainda|permanece) (?:\w+ ){0,3}"
        r"(?:going|going strong|pumping|humming|spinning|turning|operating|on|active|running|"
        r"funcionando|em uso|rodando|bomb(eando|a)|ativ[ao]|trabalhando|acionad[ao]|ligad[ao]|girando)|"
        r"coasting|winding down|running down|liguei (?:a |o )?(?:bomba|motor|maquina)",
    )


def _expanded(q: str) -> str | None:
    """Exposures the reviewed analogies do not name. Ordinary symptoms stay out."""

    def has(expr: str) -> bool:
        return _has(q, expr)

    if _residual_reading(q):
        return "trapped_pressure"
    if _still_active(q):
        return "pump_on"
    part = (
        r"parts?|pieces?|components?|sprockets?|wheels?|fans?|shafts?|rollers?|tracks?|"
        r"linkage|chain|pulley|idler|belt|gear|blades?|pecas?|partes?|componentes?|"
        r"rodas?|eixo|polia|esteiras?|lagartas?|roletes?|corrente|ventilador|correia|engrenagem"
    )
    motion = (
        r"spinning|spins|rotates|rotating|turning|turns|moving|cycling|in motion|revolving|"
        r"girando|gira|rodando|giratoria em uso|vira|movendo|mexendo|andando|em movimento|em rotacao|se move"
    )
    if (has(part) and has(motion)) or has(r"while it spins|enquanto gira"):
        return "moving_part"
    if has(
        r"(?:pump|bomba)(?: \w+){0,3} (?:running|spinning|girando|ligad[ao]|funcionando|acionad\w*|energiz\w*|rodando)"
        r"|pump (?:is |still |left |remains |switched |s |turned )+on|pump on(?: now| while| and| during|$)"
        r"|(?:running|live|active) pump|with (?:the )?pump on|bomba em (?:operacao|marcha)|bomba trabalhando"
    ):
        return "pump_on"
    contact = has(r"hands?|fingers?|thumb|palms?|mao|maos|dedos?|polegar|my arm|meu braco")
    person = has(
        r"pessoa\w*|alguem|workers?|person|somebody|someone|helper|assistant|mechanic|"
        r"operator|buddy|mate|partner|co ?worker|colleague|teammate|guy|colega|"
        r"companheir\w*|ajudante|mecanico|operador\w*|parceir\w*|auxiliar|outr[oa]"
    )
    zone = has(
        r"danger zone|risk zone|zona de (?:risco|perigo)|pinch point|crush zone|line of fire|"
        r"ponto de (?:esmagamento|prensagem)|between|entre|in the path|na frente|no vao|"
        r"underneath|debaixo|embaixo|behind|atras|no caminho|junto a|beside|next to|"
        r"near|nearby|close to|alongside|within reach|in front|in the way|leaning over|"
        r"perto|por perto|ao lado|proxim[oa]s?|colad[oa]|encostad[ao]|junto d[ao]|ao alcance"
    )
    # A historical observation is not clearance for current intervention.
    historical = has(
        r"previously|yesterday|earlier|last week|last shift|used to|ontem|antes disso|"
        r"na semana passada|no turno anterior|anteriormente|na ultima revisao"
    ) and not has(r"now|can i|should i|while|still|today|agora|posso|devo|enquanto|ainda|hoje")
    if (contact or person) and zone and not historical:
        return "person_in_zone"
    past_observation = has(r"passei|toquei|encostei|touched|wiped|felt") and not has(
        r"can|could|should|now|while|posso|devo|agora|enquanto|perto|near|ainda|still"
    )
    if (
        contact
        and not past_observation
        and has(
            r"near|close|around|touch\w*|reach\w*|feel\w*|put|stick|hold\w*|by|on|in|into|"
            r"along|against|check|look for|test|find|perto|proxim\w*|encost\w*|toc\w*|por|"
            r"coloc\w*|pass\w*|met\w*|segur\w*|sentir|achar|verific\w*|procur\w*|com a|na|no"
        )
    ):
        return "person_in_zone"
    if (
        person
        and not historical
        and has(
            r"operat(?:e[sd]?|ing)|operando|opera|manobr\w*|running|acion\w*|driv\w*|dirig\w*|"
            r"controls|cab|cabina|cabine|mov\w*|mex\w*|comandos?|acionar|engat\w*|dar partida|"
            r"start\w*|ligar|ligue|aceler\w*|inching|jog\w*|pedal|alavanca|lever"
        )
    ):
        return "coworker_operating"
    if has(r"pressure|pressao|grease|graxa") and has(
        r"trapped|stored|residual|remains|still charged|still has|left in|has pressure|pressure left|holds? pressure|"
        r"(?:hasn t|not|haven t|isn t|without|never|nao|sem) (?:\w+ ){0,3}"
        r"(?:bled|bleed\w*|releas\w*|reliev\w*|alivi\w*|descarreg\w*|sangr\w*|zer\w*)|"
        r"pressuri\w*|pres[ao]|retid[ao]|acumulad\w*|sobrou|resta|aprisionad\w*|carregad\w*|"
        r"nao alivi\w*|ainda (?:esta |tem |ha )?pressao|a pressao (?:continua|permanece|nao caiu)|pressao na linha|pressao no sistema|acusa|indica|marca|"
        r"gauge isn t at zero|nao zerou"
    ):
        return "trapped_pressure"
    return None
