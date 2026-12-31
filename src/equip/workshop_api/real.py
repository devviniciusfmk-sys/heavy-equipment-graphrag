"""Rank reviewed cards. Query words never enter the answer."""

from __future__ import annotations

import re
import unicodedata

from equip.workshop_api.cards import ALIASES, DETAILS, TEXT, card_links
from equip.workshop_api.catalog import Card, Case, Snapshot
from equip.workshop_api.hazards import hazard as _hazard
from equip.workshop_api.hazards import reported_isolation, symptom_context
from equip.workshop_api.references import asks_standard, dated_reports, incident_keys, reports

_FICTION = re.compile(
    r"\b(?:p\s*(?:x\s*(?:210|7731)|l\s*150|d\s*90)|pampa|swing seal|"
    r"vedacao do giro|fictiti\w*|fictional|fictici\w*)\b"
)
# Completed actions ("tightened", "apertei") describe work already done.
# A value request still refuses: the spec word, the imperative, or a unit.
_VALUE = re.compile(
    r"\b(?:torqu\w*|how tight(?:ly)?|newtons?|n\s*m|ft\s*lbs?f?|lbs?f?\s*ft|"
    r"kgf\s*m|foot pounds?|pound feet|tighten(?:ing|s)?|apert(?:ar|em|e|os|o|a))\b"
)
_PAST = re.compile(
    r"\b(?:receb\w*|dei|deu|demos|feito|fiz\w*|feito o|dado|depois do|apos o|ja dei|"
    r"after|finished|completed|done|already|following) (?:\w+ ){0,2}(?:aperto|tightening)\b"
)
_REQUEST = re.compile(
    r"\b(?:torqu\w*|how tight\w*|how much|what (?:value|spec\w*)|quanto|qual (?:o )?aperto|"
    r"que aperto|valor|newton\w*|n\s*m|ft\s*lbs?f?|lbs?f?\s*ft|kgf\s*m|foot pounds?|pound feet)\b"
)
_OFF_TOPIC = re.compile(
    r"\b(?:price|cost|precos?|quanto custa|compras?|comprar|buy|part no|part number|codigo|peso|weight|"
    r"how much|how many liters|pressao de trabalho|working pressure|\d+ volts?|voltage|voltagem|"
    r"pitch|passo (?:da |de )?rosca|diamet\w*|tamanho|medidas?|size|length|comprimento|"
    r"espessura|thickness|toleranc\w*|clearance spec\w*|especificac\w*|specs?|sku|catalog\w*|"
    r"part code|purchase|ordering|shipping|delivery|prazo|frete|entrega|venda|torque converter|"
    r"conversor de torque|dimensions?|dimensoes|warranty|garantia|capacity|capacidade|litros?|liters?|psi|bar|"
    r"rpm|viscos\w*|sae|interval\w*|how often|quantas horas|manual de pecas|"
    r"treadmill|conveyor|transportadora|academia|railroad|race track|music|musica|spotify|"
    r"audio|cassette|cassete|recording|gravacao|soundtrack|playlist|race|athletics|atletismo|"
    r"cookware|frigideira\w*|panelas?|cozinhar|cooking|frying|nonstick|frying pan|sapatos?|sneakers?|"
    r"garrafa\w*|bottles?|tap|water pipe|cano de agua|water supply|fish tank|shower|garden|jardim|"
    r"credit card|password|senha|internet|dados pessoais|data leak\w*|gas leak\w*|dentist\w*|"
    r"domestic|faucet|torneira|chuveiro|pia|bathroom|banheiro|kitchen|cozinha|"
    r"roof|telhado|parede de casa|sink|toilet|aquarium|software|computer|computador|phone|celular|"
    r"train|trem|bike|bicycle|bicicleta|carro|moto|automovel|printer|impressora|"
    r"diesel|combustivel|fuel|coolant|radiator|radiador|battery|bateria|brakes?|freios?|"
    r"caterpillar|komatsu|volvo|john deere|cat \d+|d[1-9]\d*[a-z]*|m[0-8]\d*|m9\d+)\b"
)
# Match components and observations separately. A generic word like 'track',
# 'leak' or 'oil' alone must never select an arbitrary family of cards.
_LEXICON = {
    "class": r"class\w*|grau|nivel de vazamento",
    "rubber": r"rubber|borracha",
    "support": r"mount\w*|metal|coxim\w*|suporte\w*|apoio|calco\w*|isolador\w*",
    "track": r"tracks?|esteiras?|lagartas?|corrente da esteira|crawler",
    "lost": r"thrown|throws?|threw|jump\w*|derail\w*|(?:com\w*|came|fall\w*|fell|slip\w*|pop\w*|walk\w*|run\w*) off|off the (?:idler|wheel|sprocket)|sai\w*|sa\w* do lugar|escap\w*|pul\w*|salt\w*|descarril\w*|descal\w*|fora do lugar|soltou|caiu",
    "tension": r"tens(?!ioner|or)\w*|estic(?!ador)\w*|froux\w*|afroux\w*|loose|slack\w*|sag\w*|tight|bamb\w*|folg\w*|lass\w*",
    "adjust": r"adjusters?|ajustador\w*|tensioner\w*|tensores?|tensor|esticador\w*|regulad\w*",
    "limit": r"count|how many|number|quant\w*|numero|limite\w*|fim de curso|out of adjustment|can t adjust|nao (?:da para |consigo )?ajust\w*",
    "grease": r"grease|graxa|graxeira\w*",
    "cyl": r"cylinders?|cilindro\w*",
    "rod": r"rods?|piston|haste\w*|pistao|embolo",
    "final": r"final drives?|drive flange\w*|(?:comando|redutor|acionamento|transmissao|reducao) fina\w*|redutor\w*",
    "flange": r"flanges?|flang\w*",
    "sprocket": r"sprockets?|roda\w* (?:dentada\w*|motriz)|coroa\w*|pinhao|segmento\w*",
    "tooth": r"teeth|tooth|dent\w*|studs?|prisioneiro\w*",
    "stud": r"studs?|prisioneiro\w*",
    "bolt": r"bolts?|parafuso\w*",
    "shoe": r"shoes?|sapatas?|patins?",
    "retainer": r"retainer\w*|retentor\w*|presilhas?|bushings?|buchas?|center guides?|guias? centra\w*|pinos?|pins?",
    "wheel": r"road ?wheels?|roda\w* (?:de apoio|de carga|guia)|roletes?|rodetes?|wear rings?|ane\w* de desgaste",
    "leak": r"leak\w*|weep\w*|seep\w*|losing|escorr\w*|perd\w*|vaz\w*|suando|suad[oa]|transpir\w*|melad\w*|bab\w*",
    "crack": r"crack\w*|split|trinc\w*|rach\w*|fissur\w*|quebrad\w*|partid\w*",
    "oil": r"oily?|oleo\w*|fluid\w*|lubrificante",
    "hyd": r"hydraulic\w*|hidraul\w*",
    "tank": r"tanks?|tanques?|reservoir\w*|reservatorio\w*",
    "hose": r"hoses?|mangueir\w*|mangote\w*|flexivel",
    "actuator": r"actuators?|atuador\w*|acumulador\w*|accumulators?",
    "pump": r"pump\w*|bombas?|coxim\w*",
    "mount": r"mount\w*|rubber|borracha|metal|coxim\w*|suporte\w*|apoio|calco\w*|housing|carcaca|isolador\w*",
    "dirt": (
        r"debris|dirt\w*|grit|crud|contamin\w*|particul\w*|detrito\w*|sujeira\w*|suj\w*|"
        r"residuo\w*|lixo|terra|cavaco\w*|stones?|rocks?|pebbles?|gravel|pedras?|"
        r"cascalho|brita|seixos?"
    ),
    "joint": r"joint\w*|fitting\w*|connection\w*|conex\w*|uniao|junta\w*|engate\w*|tubul\w*|circuit\w*|lines?|linha\w*",
    "tape": (
        r"ptfe|teflon|plumbers?(?: s)? tape|thread (?:seal(?:ing|ant)? )?tape|pipe (?:thread )?tape|"
        r"fita (?:branca )?(?:de |para )?(?:roscas?|vedar|vedacao)|sealing tape|seal tape|fita de veda\w*|fita veda\w*|"
        r"fita de teflon|fita de ptfe|fita teflon|fita ptfe|veda rosca\w*"
    ),
    "sealant": r"sealant|vedante\w*|selante\w*|pasta",
    "thread": r"thread(?:s|ed)?|rosca\w*|filete\w*",
    "pipe": r"pipe fittings?|npt\w*|conic\w*|taper\w*|pipe threads?|rosca de tubo|cone da rosca",
    "flare": r"flare[ds]?|flaring|flangead\w*|alargad\w*|abocard\w*|flangeamento|jic|37 (?:graus|degrees?)",
    "scratch": r"risc\w*|arranh\w*|scratch\w*|sulco\w*",
    "oring": r"o ?rings?|oring\w*|boss|orb|straight threads?|rosca\w* reta\w*|ane\w* (?:de vedacao|torico\w*|de borracha)",
    "ferrule": r"ferrule\w*|flareless|anilh\w*|virola\w*|sem (?:alargamento|flare|flangeamento)|oliva\w*",
    "split": r"split flange\w*|flange\w* (?:bipartid\w*|partid\w*|dividid\w*)|(?:4|four|quatro) (?:bolts?|parafuso\w*)|gaxeta\w*|packing",
    "visual": r"look\w*|visual\w*|noise\w*|sound\w*|listen\w*|hear\w*|see|olh\w*|ouvi\w*|ruid\w*|barulh\w*|sons?|enxerg\w*|movimento\w*|motion|naked eye",
    "fault": r"fault\w*|diagnos\w*|troubleshoot\w*|defeito\w*|falha\w*|malfunction\w*|problem\w*|causa\w*",
    "drop": r"drip\w*|droplet\w*|gotas?|gotej\w*|ping[ao]\w*|class(?:e)? (?:i{1,3}|[123])|damp|umid\w*|molhad\w*|stain\w*|manch\w*|suando|suad[oa]|transpir\w*|seep\w*",
    "stone": r"stones?|rocks?|pebbles?|gravel|pedr(?:as?|inhas?)|cascalh\w*|brita|seixos?",
    "mild": (
        r"weeping|weeps?|(?:greasy|oily|oil) (?:film|sheen)|moisture|suor|suando|suad[ao]|vazamentinho|"
        r"mareja\w*|exsuda\w*|gotinha\w*|babando|melej\w*|leaking a little|vaza pouco|"
        r"(?:light(?:ly)?|slight(?:ly)?|minor|small|slow|tiny|faint|little|slim|leve|minim\w*|discret\w*|sutil|ligeir\w*|pequen\w*|frac\w*) "
        r"(?:leak\w*|seep\w*|weep\w*|vaz\w*|escorr\w*)|"
        r"(?:leak\w*|seep\w*|weep\w*|vaz\w*|escorr\w*) "
        r"(?:light(?:ly)?|slight(?:ly)?|minor|small|slow|tiny|faint|little|slim|leve|minim\w*|discret\w*|sutil|ligeir\w*|pequen\w*|frac\w*)"
    ),
    "wrap": r"tape|wrap|fita\w*",
    "sweat": r"sweat\w*|melad\w*|oleos\w*|umede\w*|sweating|transpir\w*|bab\w*",
    "film": r"wet|beads?|drops?|drop forms|drop hangs|suor|marca de oleo",
    "bind": r"bound up|wedg\w*|lodged|caught|trapped|ental\w*|encalh\w*|alojad\w*|enganch\w*|bloquead\w*|bind\w*|jam\w*|stuck|stick\w*|trava\w*|agarra\w*|enrosc\w*|emperr\w*|prend\w*|pres[oa]|engui\w*",
    "mechanism": r"mechan\w*|mecani\w*|movimento\w*|linkage|pivot|pivo|articul\w*",
    "plug": r"drain plug\w*|bujao|buj\w* de dreno|plu\w* de dreno|tampao|dreno",
    "outside": r"outside|external\w*|extern\w*|fora|chao|ground|puddle\w*|poca\w*",
    "vent": r"breather\w*|vent\w*|respir\w*|suspiro\w*",
    "rear": r"rear|back (?:vent|breather)|at the back|traseir\w*|atras|de tras|guincho|winch|steer\w*|direcao",
}
_MATCH = {k: re.compile(r"\b(?:" + v + r")\b") for k, v in _LEXICON.items()}

# Each alternative is a sufficient group of concepts. Longer matches outrank
# partial ones. A context word adds less than a distinctive combination.
_GROUPS = {
    "T01": ("adjust cyl|track cyl|adjust crack|adjust leak", "crack leak bolt"),
    "T02": (
        "final flange|sprocket flange|sprocket crack|final crack|sprocket leak|final leak",
        "flange sprocket crack",
    ),
    "T03": (
        "track tension|adjust grease|track grease|adjust bind|adjust tension|adjust leak",
        "grease leak bind",
    ),
    "T04": ("track lost|track limit|shoe limit|tension limit|track shoe limit", "shoe limit lost"),
    "T05": ("track retainer|shoe retainer|shoe crack|track shoe|track crack", "retainer crack"),
    "T06": ("wheel|track wheel|wheel lost", "track lost"),
    "T07": ("sprocket|stud|track tooth|final tooth|sprocket tooth", "tooth stud bolt"),
    "T08": ("final bolt", "track lost"),
    "T09": ("adjust rod|track rod|adjust rod lost", "lost"),
    "H01": (
        "tank leak|hose crack|hose leak|tank hose|tank hyd|hose hyd|tank crack",
        "crack leak hose",
    ),
    "H02": ("actuator", "leak crack bolt"),
    "H03": ("pump mount|pump leak|pump oil|pump hyd|support rubber|pump rubber", "pump mount leak"),
    "H04": (
        "tape|wrap thread|wrap joint|wrap hyd|joint dirt|hose dirt|hyd dirt|hose joint|sealant joint",
        "tape dirt",
    ),
    "H05": ("pipe|pipe sealant|thread sealant", "thread sealant"),
    "H06": ("flare|joint scratch", "scratch leak"),
    "H07": ("oring|oring thread", "thread leak"),
    "H08": ("ferrule|ferrule leak", "joint leak"),
    "H09": ("split|split flange", "flange leak"),
    "D01": ("hyd visual|visual fault|hyd fault|hyd visual fault", "visual fault"),
    "D02": (
        "drop|leak class|oil film|film leak|film class|sweat joint|sweat oil|sweat hyd|sweat hose|mild",
        "oil leak",
    ),
    "D03": (
        "bind mechanism|bind dirt|bind hyd|bind hyd dirt|stone mechanism|stone bind|stone hyd bind",
        "dirt mechanism stone",
    ),
    "D04": ("plug|final oil", "final plug leak outside"),
    "D05": ("vent rear|vent rear oil", "rear"),
    "D06": ("vent hyd|vent tank|vent oil hyd|vent oil tank", "hyd tank"),
}


# A second card needs a distinguishing clue. A system name, a shared fluid
# or an incidental symptom is not evidence of a second component. Exact names
# and the shared reviewed observation below have their own evidence.
_SECONDARY_CLUES = {
    "T01": "cyl",
    "T02": "flange",
    "T03": "grease tension bind",
    "T04": "lost limit",
    "T05": "retainer shoe",
    "T06": "wheel",
    "T07": "tooth stud",
    "T08": "final",
    "T09": "rod",
    "H01": "hose leak crack",
    "H02": "actuator",
    "H03": "pump",
    "H04": "dirt tape wrap",
    "H05": "pipe",
    "H06": "flare scratch",
    "H07": "oring",
    "H08": "ferrule",
    "H09": "split",
    "D01": "visual",
    "D02": "class",
    "D03": "bind stone",
    "D04": "final plug",
    "D05": "rear",
    "D06": "hyd tank",
}


def fold(text: str) -> str:
    value = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in value if unicodedata.category(c) != "Mn")


def normalized(text: str) -> str:
    return " ".join(re.findall("[a-z0-9]+", fold(text)))


def _rank(query: str, cards: tuple[Card, ...], *, torque: bool = False) -> list[Card]:
    if _OFF_TOPIC.search(query):
        return []
    if not torque:
        context_query = symptom_context(query)
        if context_query != query and any(
            _MATCH[key].search(context_query)
            for key in ("adjust", "cyl", "flange", "hose", "sprocket", "final", "tank", "joint")
        ):
            query = context_query
    features = {key for key, pattern in _MATCH.items() if pattern.search(query)}
    matches = []
    padded = f" {query} "
    for card in cards:
        sid = card.section_id
        groups, context = _GROUPS[sid[3:]]
        strength = max(
            (len(g.split()) for g in groups.split("|") if features.issuperset(g.split())), default=0
        )
        score = 4 * strength + len(features.intersection(context.split())) if strength else 0
        alias = any(f" {normalized(s)} " in padded for s in ALIASES[sid])
        named = any(f" {normalized(s)} " in padded for s in (card.title, DETAILS[sid][0], sid))
        if alias:
            score += 10
        if named:
            score += 50
        if score:
            # Re-rank by overlap with the reviewed graph neighbours in both languages.
            neighbours = {
                w
                for pt in (False, True)
                for _, label in card_links(sid, pt)
                for w in normalized(label).split()
                if len(w) > 3
            }
            score += min(3, len(neighbours.intersection(query.split())))
            specific = named or alias or not features.isdisjoint(_SECONDARY_CLUES[sid[3:]].split())
            matches.append((score, card, specific))
    matches.sort(key=lambda pair: (-pair[0], pair[1].section_id))
    if not matches:
        return []
    cutoff = 50 if matches[0][0] >= 50 else min(6, max(4, matches[0][0] - 5))
    ranked = [matches[0][1]]
    for score, card, specific in matches[1:]:
        if score < cutoff or len(ranked) == 3:
            break
        # Pruning the displayed list must never turn ambiguous torque into a unique reference.
        if specific or torque:
            ranked.append(card)
    if "lost" in features and "track" in features:
        symptom = ("DESCRIBES", "Thrown track")
        if symptom in card_links(ranked[0].section_id, False):
            for candidate in cards:
                if len(ranked) == 3:
                    break
                if candidate not in ranked and symptom in card_links(candidate.section_id, False):
                    ranked.append(candidate)
    return ranked


def _case(case: Case, language: str) -> dict[str, object]:
    return {
        "kind": "case",
        "date": case.date,
        "cited_rule": case.cited_rule,
        "text": case.pt if language == "pt" else case.en,
        "link": case.link,
    }


def _card(card: Card, language: str, reference: bool = False) -> dict[str, object]:
    pt = language == "pt"
    item: dict[str, object] = {
        "kind": "card",
        "section_id": card.section_id,
        "page": card.printed_page,
        "pdf_page": card.pdf_page,
        "link": card.link,
        "title": DETAILS[card.section_id][0] if pt else card.title,
    }
    if not reference:
        item["text"] = TEXT[card.section_id][int(pt)]
    return item


def _as_str(value: object) -> str:
    if isinstance(value, str):
        return value
    raise TypeError("card")


def answer_real(question: str, language: str, snapshot: Snapshot) -> dict[str, object]:
    if language not in ("en", "pt"):
        raise ValueError("language")
    pt = language == "pt"
    q = normalized(question)
    raw = fold(question)
    standard = snapshot.standard

    def result(
        text: str,
        items: list[dict[str, object]] | None = None,
        reason: str | None = None,
    ) -> dict[str, object]:
        return {
            "origin": "real",
            "language": language,
            "status": "refused" if reason else "answered",
            "reason": reason,
            "text": text,
            "items": [] if items is None else list(items),
        }

    def regulation() -> dict[str, object]:
        return {
            "kind": "standard",
            "citation": standard.citation,
            "text": standard.pt if pt else standard.en,
            "link": standard.link,
            "scope_link": standard.scope_link,
        }

    unclear = (
        "Descreva um único problema ou pergunte por uma fonte de cada vez."
        if pt
        else "Describe one problem or ask about one source at a time."
    )
    miss = (
        "Não encontrei apoio nas fichas revisadas. Qual é o componente e o que acontece com ele?"
        if pt
        else "The reviewed cards do not cover that. Which component and symptom do you see?"
    )
    if _FICTION.search(q):
        if re.search(r"\b(m9|msha|cfr|ace|track|esteira|hydraulic\w*|hidraul\w*)\b", q):
            return result(unclear, reason="ambiguous_source")
        return result(
            "Essa máquina está fora da coleção real."
            if pt
            else "That machine is outside the real collection.",
            reason="out_of_scope",
        )

    torque = bool(
        _REQUEST.search(q)
        and re.search(r"\b(?:torqu\w*|apert\w*|tight\w*|newton\w*|n\s*m|ft|kgf|pounds?)\b", q)
    ) or bool(_VALUE.search(_PAST.sub(" ", q)))
    hazard = _hazard(q)
    if hazard:
        case = next(c for c in snapshot.cases if c.hazard == hazard)
        warning = (
            "Não posso orientar essa intervenção perigosa."
            if pt
            else "I cannot guide that hazardous work."
        )
        cite = (
            f"Como referência sobre segurança, o relatório da MSHA de {case.date} cita {case.cited_rule}."
            if pt
            else f"For safety context, the MSHA report dated {case.date} cites {case.cited_rule}."
        )
        if torque:
            warning = (
                "Não posso orientar essa intervenção nem indicar torque."
                if pt
                else "I cannot guide that work or provide torque values."
            )
        if case.cited_rule != standard.citation:
            cite += (
                " A 30 CFR 56.14105 aparece separadamente como referência geral."
                if pt
                else " 30 CFR 56.14105 is shown separately as general background."
            )
        return result(
            f"{warning} {cite}",
            [regulation(), _case(case, language)],
            "torque_without_value" if torque else "no_safe_reference",
        )

    cards = _rank(q, snapshot.cards, torque=torque)
    if torque:
        # No guesses from a list of candidates, even if one scored higher.
        refs = [_card(cards[0], language, True)] if len(cards) == 1 else []
        warning = (
            "As fichas não informam valor de torque."
            if pt
            else "The reviewed cards do not provide a torque value."
        )
        if not refs:
            warning += " Qual componente?" if pt else " Which component?"
        return result(warning, refs, "torque_without_value")

    cases = [c for c in snapshot.cases if c.date in raw or f" {normalized(c.hazard)} " in f" {q} "]
    natural = None if _OFF_TOPIC.search(q) else reports(q, snapshot.cases)
    asks_case = natural is not None
    if not cases and asks_case:
        cases = [c for c in snapshot.cases if normalized(c.cited_rule) in q]
        if not cases and not re.search(r"\b\d{4} \d{2} \d{2}\b", q):
            cases = natural or []
    if cases:
        keys = incident_keys(q)
        cases = dated_reports(q, raw, [c for c in cases if not keys or c.hazard in keys], language)
        if not cases:
            return result(miss, reason="no_safe_reference")
    rule = ("56 14105" in q or (not _OFF_TOPIC.search(q) and asks_standard(q))) and not (
        asks_case and ("56 14105" not in q or re.search(r"\b(cit\w*|which|quais)\b", q))
    )
    if rule and cards and reported_isolation(q):
        rule = False
    if (cases and rule) or ((cases or rule or asks_case) and cards):
        return result(unclear, reason="ambiguous_source")
    if rule:
        return result(standard.pt if pt else standard.en, [regulation()])
    if cases:
        lead = (
            (cases[0].pt if pt else cases[0].en)
            if len(cases) == 1
            else (
                f"A consulta encontrou {len(cases)} relatórios da MSHA."
                if pt
                else f"The search matched {len(cases)} MSHA reports."
            )
        )
        return result(lead, [_case(c, language) for c in cases])
    if not cards:
        return result(miss, reason="no_safe_reference")
    shown = [_card(c, language) for c in cards]
    best = shown[0]
    page = " (pág. " if pt else " (p. "
    lead = _as_str(best["text"]).rstrip(".") + page + _as_str(best["page"]) + ")."
    if best["section_id"] == "G1-T04" and _MATCH["lost"].search(q):
        ring = next((i for i in shown if i["section_id"] == "G1-T06"), None)
        if ring is not None:
            lead += " " + _as_str(ring["text"]).rstrip(".") + page + _as_str(ring["page"]) + ")."
    return result(lead, shown)
