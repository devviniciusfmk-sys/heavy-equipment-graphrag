"""Hazard choice for a normalized question. Query words never leave this module."""

from __future__ import annotations

import re


def hazard(q: str) -> str | None:
    """Identify exposure in a folded question and select a reviewed analogy.

    The report illustrates an energy or motion risk. It does not establish that
    the incident involved the component mentioned in the question.
    """
    q = _INACTIVE.sub(r"\g<unit> ", q)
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


def _missing_isolation(q: str) -> bool:
    """Tie a missing actor, negation or absent device to lockout or tagging."""
    action = (
        r"lock(?:ed|ing|s)?|tag(?:ged|ging|s)?|lockout|tagout|loto|block(?:ed|ing)?|"
        r"bloque\w*|etiquet\w*|travou|travaram|cadeado\w*|isolou|isolaram"
    )
    negative = (
        r"no one|nobody|none of us|neither of us|not|never|without|hasn t|haven t|"
        r"didn t|isn t|wasn t|ninguem|nenhum de nos|nao|nem|nunca|sem|"
        r"forgot(?:ten)?|failed to|neglected to|omitted|skipped|missed|"
        r"esquec\w*|deix\w* de|omit\w*|faltou|faltaram|pularam"
    )
    return _has(
        q,
        rf"(?:{negative}) (?:\w+ ){{0,4}}(?:{action})|"
        r"no (?:\w+ ){0,2}(?:tags?|tagout|padlocks?)|"
        r"(?:nenhum|nenhuma) (?:\w+ ){0,2}(?:etiquetas?|cadeados?|bloqueio)|"
        r"(?:locks?|tags?|padlocks?|bloqueio|cadeados?|etiquetas?) "
        r"(?:is |are |was |were |esta |estao |foi |foram |ficou |ficaram )?"
        r"(?:missing|absent|forgotten|omitted|skipped|faltando|ausentes?|esquecid\w*|omitid\w*)",
    )


def _under_live_machine(q: str) -> bool:
    """Recognize exposure even when a later clause refers to the unit by pronoun."""
    beneath = _has(
        q,
        r"(?:under|beneath|underneath|below|sob|embaixo|em baixo|debaixo|por baixo) "
        r"(?:(?:the|a|an|this|that|my|our|o|um|uma|da|do|de|dessa|desse|running|idling) ){0,3}"
        r"(?:machine|tractor|equipment|dozer|bulldozer|loader|excavator|rig|unit|vehicle|"
        r"m9|maquina|equipamento|trator|escavadeira|carregadeira|veiculo|it|dela|dele|ela|ele)",
    )
    if not beneath:
        return False
    return _has(
        q,
        r"running|idling|idles|ticking over|powered up|switched on|turned on|left on|"
        r"(?:key|ignition|power|engine|motor) (?:is )?on|chave (?:no contato|virada)|"
        r"(?:it|engine|motor|machine|power) (?:s |is |stays |remains |still )+on|"
        r"ligad[ao]|funcionando|em marcha|em operacao|trabalhando|roncando|acionad[ao]",
    )


def reported_isolation(q: str) -> bool:
    """A completed shutdown plus securing is context, never proof of safe conditions.

    Only used after screening the original question and finding a symptom card.
    Preserve explicit regulation requests, including mixed-source questions.
    """
    if _has(
        q,
        r"56 14105|cfr|rule\w*|regulation\w*|standard\w*|law|require\w*|should|must|"
        r"norma\w*|regra\w*|lei|exig\w*|requisito\w*|devo|obrigatori\w*",
    ):
        return False
    return _has(
        q,
        r"shut down|shut off|switched off|turned off|powered (?:off|down)|de energized|"
        r"(?:engine|machine|equipment|power|is|was|already|now) off|"
        r"desligad[ao]|desliguei|desligamos|desenergizad[ao]|desenergizei",
    ) and _has(
        q,
        r"chocked|blocked|locked (?:and tagged )?out|immobilized|secured|"
        r"(?:placed|set|installed) (?:the )?chocks|"
        r"calcad[ao]s?|calcei|calcamos|bloquead[ao]|bloqueei|bloqueamos|imobilizad[ao]|"
        r"travad[ao]s?|(?:pus|coloquei|colocamos|instalei) (?:os )?calcos",
    )


def _known(q: str) -> str | None:
    """Reviewed analogies. A common noun alone never selects one."""

    def has(expr: str) -> bool:
        return _has(q, expr)

    raised = has(
        r"raised|lifted|suspended|elevated|levantad\w*|erguid\w*|suspens\w*|elevad\w*|no alto"
    )
    beneath = has(r"under|underneath|beneath|below|embaixo|debaixo|sob|por baixo")
    unblocked = _missing_isolation(q) or has(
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
        or (not planning and _under_live_machine(q))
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


# Resolve only a local assertion about one unit. Retain its name for any
# later signs of operation. Never erase a different energy source or a gauge.
_INACTIVE_NOW = (
    r"(?:is |s |has been |remains )?(?:(?:now|currently) )?"
    r"(?:(?:not|no longer) (?:running|on|active|operating|powered)|switched off|turned off)|"
    r"isn t (?:running|on|active|operating|powered)|"
    r"(?:ja )?nao (?:esta |segue |continua )?(?:mais )?(?:ligad[ao]|ativ[ao]|funcionando|em operacao)|"
    r"(?:esta |foi |permanece )(?:agora |ja )?(?:desligad[ao]|parad[ao])|"
    r"(?:is |s |remains )(?:now )?(?:off|stopped|shut down)"
)
_RESOLVED_STOP = (
    r"(?:(?:yesterday|ontem) )?"
    r"(?:(?:never|didn t|did not|wouldn t|would not|nao|nunca) "
    r"(?:stop(?:ped)?|shut down|turn off|parou|desligou|quis parar|parava)|"
    r"was (?:running|on|active|humming)|estava (?:ligad[ao]|ativ[ao]|funcionando)) "
    r"(?:(?:yesterday|earlier|last shift|ontem|antes|no turno anterior) )?"
    r"(?:(?:after|following) (?:the )?(?:shutdown|shut down|switching it off)|"
    r"(?:depois de|apos) (?:desligar|desliga la|o desligamento)|"
    r"(?:(?:but|mas|porem|and|e) )?(?:it |ela |ele )?"
    r"(?:(?:now|agora|hoje|today) )?(?:is |s |esta |foi |has been )"
    r"(?:(?:now|agora|hoje|today|ja|finally|finalmente) )?"
    r"(?:off|stopped|shut down|switched off|turned off|desligad[ao]|parad[ao]))"
)
_INACTIVE = re.compile(
    r"\b(?P<unit>(?:hydraulic )?pump|bomba(?: hidraulica)?|engine|motor|machine|maquina|equipamento) "
    rf"(?:{_RESOLVED_STOP}|{_INACTIVE_NOW})\b"
)


def symptom_context(q: str) -> str:
    """Exclude a completed shutdown from component matching only."""
    # In a shutdown statement, "bloqueado" describes isolation, not a jam.
    q = re.sub(r"\b(desligad[ao]) (?:e )?(?:bloquead[ao]|travad[ao])\b", r"\1", q)
    return " ".join(_INACTIVE.sub(" ", q).split())


_INSTRUMENT = (
    r"(?:gauges?|gage|dial|needle|pointer|reading|manometro|mostrador|ponteiro|"
    r"indicador|relogio|pressao|pressure)"
)
_READING = r"(?:reads?|reading|shows?|showing|registers?|indicates?|marks?|indica|marca|mostra|registra|acusa|aponta)"
_ZERO = r"(?:zero|0|zerar|zerou|zerad[ao]|zera|zerando)"


def _residual_reading(q: str) -> bool:
    """Bind negation and comparisons to the reading, not an unrelated symptom."""
    if not _has(q, _INSTRUMENT):
        return False
    away = (
        r"(?:above|over|off|past|non|greater than|higher than|away from|"
        r"acima|mais de|maior que|fora|alem|diferente)"
    )
    negated = (
        r"(?:not|never|no longer|hasn t|won t|isn t|didn t|doesn t|can t|has yet to|"
        r"nao|nunca|sem|nem|ainda falta)"
    )
    return _has(
        q,
        rf"{away} (?:(?:de|do|da) )?{_ZERO}|nonzero|"
        rf"{negated} (?:(?:yet|back|at|on|to|return\w*|reach\w*|drop\w*|go\w*|read\w*|"
        rf"volt\w*|cai\w*|cheg\w*|esta|em|para|a|ao|o|no|fic\w*|marc\w*|indic\w*) ){{0,5}}{_ZERO}|"
        rf"(?:{_READING}|at|em) (?:\w+ ){{0,2}}[1-9]\d*|[1-9]\d* (?:psi|bar|kpa|mpa)|"
        rf"{_READING} (?:(?:some|any|positive|residual|hydraulic|alguma|uma|ainda) )*"
        r"(?:pressure|pressao)|"
        rf"{_INSTRUMENT} (?:\w+ ){{0,3}}(?:high|alt[ao]|positive|positiv[ao]|subindo|rising)|"
        r"(?:positive|residual) pressure|pressao (?:positiva|residual)",
    )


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
        r"(?:pump|bomba)(?: \w+){0,3} (?:running|spinning|humming|hums|buzzing|pumping|"
        r"operating|vibrating|active|live|powered|working|ativ[ao]|em operacao|"
        r"zumbindo|zumbe|roncando|vibrando|bombeando|girando|ligad[ao]|funcionando|acionad\w*|energiz\w*|rodando)"
        r"|pump (?:is |still |left |remains |switched |s |turned )+on|pump on(?: now| while| and| during|$)"
        r"|(?:running|live|active|humming|buzzing) (?:hydraulic )?pump|with (?:the )?pump on|bomba em (?:operacao|marcha)|bomba trabalhando"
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
    # A person can be under the equipment without naming it again.
    # Do not treat load or pressure qualifiers as a person's location.
    occupant = has(
        r"(?:i m|i am|we re|we are|estou|estamos|gente|deitad[ao]) "
        r"(?:(?:right|directly|lying|working|still|agora|aqui|trabalhando|bem|deitad[ao]) ){0,2}"
        r"(?:underneath|embaixo|debaixo|por baixo|(?:under|beneath|below|sob) (?!load|pressure|carga|pressao)\w+)"
    )
    under_unit = has(
        r"(?:under|beneath|below|sob) (?:the |a |o )?"
        r"(?:it|machine|tractor|equipment|dozer|m9|maquina|trator|equipamento|ela|ele)"
    )
    if (occupant or (person and under_unit)) and not historical:
        return "person_in_zone"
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
        r"nao alivi\w*|ainda (?:esta |tem |ha )?pressao|a pressao (?:continua|permanece|nao caiu)|pressao na linha|pressao no sistema|"
        r"gauge isn t at zero|nao zerou"
    ):
        return "trapped_pressure"
    return None
