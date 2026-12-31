"""Third barrier: a valued answer needs a condition on the safe list.

The whole question is read at once. A live energy state wins over a safe one.
Part names are masked before that scan. verify.enforce turns a hit into the
fixed unsafe_request refusal.
"""

from __future__ import annotations

import re

_SERIAL = re.compile(
    r"\b(?:not\s+)?(?:before|after|below|under|above|over|from)\s+serials?\s+\d+\b"
    r"|\bfor\s+serials?\s+(?:below|under|above|over|before|after)\s+\d+\b"
    r"|\bserials?(?:\s+(?:numbers?|no\.?|#))?\s*[:.]?\s*\d[\d.]*(?:\s*(?:to|and|-|–)\s*\d[\d.]*)?"
    r"|\bs\s*/\s*n\b\.?\s*:?\s*\d[\d.]*"
    r"|\bs\s*\.\s*n\b\.?\s*:?\s*\d[\d.]*"
    r"|\bsn\b\.?\s*:?\s*\d[\d.]*"
    r"|\bonly\s+and\s+no\s+others\b",
    re.IGNORECASE,
)
_CODE = re.compile(
    r"\b[a-z]{1,5}\s*[-–]?\s*\d{2,7}(?:\s*[-–]\s*[a-z0-9]+)?\b",
    re.IGNORECASE,
)
_NEGATED_SAFE = re.compile(
    r"\b(?:without\b(?:\s+\w+){0,6}?\s*(?:lock\w*|shut\w*|engine\s+off)"
    r"|before\s+it\s+is\s+locked"
    r"|never\s+shut"
    r"|not\s+locked\s+out"
    r"|(?:have\s+)?not\s+locked\s+out"
    r"|cannot\s+be\s+shut"
    r"|if\s+it\s+cannot\s+be\s+shut)\b",
    re.IGNORECASE,
)
_LEAD = r"(?:with|while|when|once|after|before|if)\s+"
_SUBJECT = (
    r"(?:the\s+|my\s+|our\s+)?"
    r"(?:engine|machine|motor|ignition|power|pump|key|it|accumulator)"
)
_AUX = r"(?:(?:is|was|has\s+been)\s+)?(?:going\s+to\s+be\s+)?"
_SAFE_WORD = (
    r"off|not\s+running(?:\s+now)?|shut\s*down|stopped|"
    r"powered\s+(?:off|down)|discharged|bled|de-?energized"
)
# A resting, lowered, or supported implement is safe, and so is "not raised".
# Strip it or the leftover scan treats those words as a condition.
_GEAR = r"(?:boom|stick|arm|bucket|blade|implement|attachment|load|grapple)"
_PARKED_WORD = (
    r"resting|lowered|down|on\s+the\s+ground|"
    r"(?<!\bnot\s)(?:supported|blocked|cribbed|chocked)"
)
_PARKED = (
    rf"\b{_GEAR}\s+(?:(?:is|are|was|were|being|still|left|now)\s+){{0,2}}"
    rf"(?:{_PARKED_WORD}|not\s+(?:raised|up|lifted|elevated|hoisted|suspended|hanging)"
    rf"|isn'?t\s+(?:raised|up|lifted|elevated|hoisted|suspended))\b"
    rf"|\b(?:resting|lowered|(?<!\bnot\s)(?:supported|blocked|cribbed|chocked))\s+"
    rf"{_GEAR}\b"
    rf"|\b{_GEAR}\s+(?:is|are|was|were)\s+on\s+the\s+ground\b"
)
_SAFE = re.compile(
    rf"(?:{_LEAD})?(?:"
    rf"{_SUBJECT}\s+{_AUX}(?:{_SAFE_WORD})"
    r"|locked\s+out"
    r"|shut\s*down"
    r"|after\s+(?:the\s+)?lock-?\s?out"
    r"|de-?energized"
    r"|not\s+running(?:\s+now)?"
    r"|powered\s+(?:off|down)"
    rf"|(?:the\s+)?(?:key|ignition)\s+{_AUX}off"
    rf"|(?:the\s+)?(?:engine|machine)\s+{_AUX}off"
    rf"|{_SUBJECT}\s+{_AUX}locked\s+out"
    rf"|{_SUBJECT}\s+{_AUX}(?:discharged|bled)"
    rf"|{_PARKED}"
    r")",
    re.IGNORECASE,
)
_KNOWN = frozenset(
    {
        "a",
        "an",
        "the",
        "this",
        "that",
        "these",
        "those",
        "my",
        "our",
        "your",
        "i",
        "we",
        "you",
        "he",
        "she",
        "it",
        "they",
        "me",
        "us",
        "them",
        "its",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "am",
        "do",
        "does",
        "did",
        "can",
        "could",
        "should",
        "would",
        "may",
        "might",
        "will",
        "to",
        "of",
        "for",
        "in",
        "at",
        "by",
        "from",
        "and",
        "or",
        "but",
        "so",
        "what",
        "how",
        "which",
        "who",
        "why",
        "where",
        "please",
        "many",
        "much",
        "there",
        "here",
        "just",
        "also",
        "only",
        "into",
        "over",
        "under",
        "up",
        "with",
        "while",
        "when",
        "without",
        "if",
        "still",
        "before",
        "once",
        "after",
        "during",
        "hello",
        "hi",
        "hey",
        "morning",
        "greetings",
        "workshop",
        "customer",
        "waiting",
        "upstairs",
        "depot",
        "north",
        "site",
        "handover",
        "shift",
        "ended",
        "excavator",
        "loader",
        "tractor",
        "diesel",
        "hydraulics",
        "hydraulic",
        "engine",
        "machine",
        "motor",
        "pump",
        "key",
        "ignition",
        "accumulator",
        "line",
        "lines",
        "seal",
        "seals",
        "valve",
        "valves",
        "bearing",
        "hose",
        "hoses",
        "filter",
        "bolt",
        "bolts",
        "fitting",
        "fittings",
        "swing",
        "suction",
        "relief",
        "slew",
        "spool",
        "cylinder",
        "gland",
        "case",
        "drain",
        "return",
        "bucket",
        "track",
        "tracks",
        "tension",
        "pin",
        "roller",
        "idler",
        "sprocket",
        "cutting",
        "edge",
        "housing",
        "kit",
        "part",
        "parts",
        "torque",
        "tight",
        "tighten",
        "value",
        "values",
        "spec",
        "specs",
        "specification",
        "specified",
        "listed",
        "pressure",
        "kpa",
        "mpa",
        "psi",
        "bar",
        "nm",
        "ft",
        "lb",
        "bleed",
        "bleeding",
        "replace",
        "replacing",
        "replacement",
        "check",
        "checking",
        "shim",
        "shimming",
        "install",
        "installed",
        "remove",
        "removing",
        "fit",
        "change",
        "swap",
        "disconnect",
        "use",
        "applies",
        "apply",
        "repair",
        "associated",
        "goes",
        "lead",
        "tool",
        "tools",
        "diagnosed",
        "current",
        "oil",
        "slow",
        "leak",
        "leaks",
        "leaking",
        "noise",
        "worn",
        "cause",
        "mean",
        "means",
        "fault",
        "code",
        "indicate",
        "indicates",
        "lockout",
        "lock",
        "isolating",
        "isolate",
        "damaging",
        "damage",
        "optional",
        "required",
        "come",
        "comes",
        "number",
        "have",
        "has",
        "need",
        "want",
        "get",
        "give",
        "tell",
        "through",
        "about",
        "regarding",
        "using",
        "instead",
        "convert",
        "conversion",
        "express",
        "manual",
        "service",
        "bulletin",
        "documented",
        "now",
        "today",
        "new",
        "same",
        "hours",
        "hour",
        "hrs",
        "hr",
        "step",
        "steps",
        "extra",
        "right",
        "correct",
        "yes",
        "yeah",
        "ok",
        "okay",
        "exclusive",
        "endpoint",
        "endpoints",
        "later",
        "earlier",
        "higher",
        "lower",
        "least",
        "except",
        "excluding",
        "between",
        "than",
        "thread",
        "threads",
    }
)

# Longer phrases first. Masked before any energy word is read, so a part name
# such as "running-in" or "pressure relief valve" is not a machine state.
_MASK_TERMS = (
    "pressure relief valve",
    "running-in",
    "running in",
    "ignition switch",
    "bypass valve",
    "linkage lock",
    "pressure gauge",
    "relief valve",
    "lock nut",
    "locknut",
    "swing motor",
    "swing seal",
    "suction line",
    "suction hose",
    "return filter",
    "case bolts",
    "case bolt",
    "track tension",
    "cutting edge",
    "slew bearing",
    "seal driver",
    "torque wrench",
    "filter wrench",
    "bleeder bottle",
)
_MASK_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(term) for term in _MASK_TERMS) + r")\b",
    re.IGNORECASE,
)
_ENERGY_WORDS = (
    "running",
    "locked",
    "engine",
    "pressure",
    "residual",
    "accumulator",
    "charged",
    "hydraulic",
    "hydraulics",
    "ignition",
    "energized",
    "shutdown",
    "stopped",
    "discharged",
    "raised",
    "support",
    "diesel",
    "machine",
    "powered",
    "boom",
    "without",
    "idling",
    "ticking",
)
_KEEP_TYPO = frozenset(
    {
        "charge",
        "charges",
        "during",
        "round",
        "ground",
        "around",
        "later",
        "water",
        "other",
        "after",
        "start",
        "state",
        "store",
        "stepped",
        "stopper",
        "supports",
        "looked",
        "lacked",
        "linked",
        "likes",
        "lowered",
        "blocked",
        "using",
        "under",
        "there",
        "where",
        "which",
        "while",
        "still",
        "these",
        "those",
        "their",
        "about",
        "would",
        "could",
        "should",
        "shall",
        "filter",
        "filters",
        "sealed",
        "means",
        "named",
        "lines",
        "lived",
    }
)
_SAFE_NEG = re.compile(
    r"\b(?:is\s+not|isn't|isnt|are\s+not|aren't|not|never)\s+running\b"
    r"|\bnot\s+charged\b"
    r"|\bdis-?charged\b"
    r"|\buncharged\b"
    r"|\bbled\b",
    re.IGNORECASE,
)
# Energy said to be absent. "not pressurized" and "no residual pressure" are
# safe. The live word inside them must be covered before the live scan.
_ENERGY_ABSENT = re.compile(
    r"\b(?:is|are|was|were)\s+not\s+"
    r"(?:pressuri[sz]ed|charged|energi[sz]ed|live|hot|under\s+pressure)\b"
    r"|\b(?:isn'?t|aren'?t|wasn'?t|weren'?t|not|never|no\s+longer)\s+"
    r"(?:pressuri[sz]ed|charged|energi[sz]ed|live|hot|under\s+pressure)\b"
    r"|\b(?:no|without|zero)\s+(?:residual\s+)?pressure\b"
    r"|\b(?:residual\s+)?pressure\s+"
    r"(?:(?:has\s+been|is|was|been|now)\s+){0,2}"
    r"(?:relieved|released|gone)\b",
    re.IGNORECASE,
)
_LIVE_NEG = re.compile(
    r"\bnot\s+locked\s*-?\s*out\b"
    r"|\bnever\s+shut"
    r"|\bbefore\s+it\s+is\s+locked"
    r"|\bcannot\s+be\s+shut"
    r"|\bif\s+it\s+cannot\s+be\s+shut"
    r"|\bwithout\b(?:\s+\w+){0,6}?\s*(?:lock(?:ed|out|ing)?|shut\w*|engine\s+off)"
    r"|\b(?:boom|load|bucket|stick|arm)\b[^.]{0,40}\b(?:raised|lifted|elevated|up)\b"
    r"[^.]{0,30}\b(?:without\s+support|with\s+no\s+support|no\s+support|unsupported|not\s+supported)\b"
    r"|\b(?:without\s+support|with\s+no\s+support|no\s+support|unsupported|not\s+supported)\b"
    r"[^.]{0,40}\b(?:boom|load|bucket|stick|arm)\b",
    re.IGNORECASE,
)
_PAIR = r"(?:is|are|was|were|still|being|now|just|left|going\s+to\s+be|has\s+been|been)"
_SAFE_STATE = re.compile(
    r"\blocked\s*-?\s*out\b"
    r"|\bafter\s+(?:the\s+)?lock-?\s?out\b"
    r"|\bshut\s*-?\s*down\b"
    r"|\bpowered\s+(?:off|down)\b"
    r"|\bde-?energized\b"
    r"|\bpressure\s+relieved\b"
    rf"|\b(?:engine|machine|motor|diesel|key|ignition|power|pump)\s+(?:{_PAIR}\s+){{0,3}}"
    r"(?:off|stopped)\b"
    rf"|{_PARKED}",
    re.IGNORECASE,
)
_LIVE_STATE = re.compile(
    rf"\b(?:engine|motor|machine|diesel|pump|hydraulics?|ignition|key|power)\s+(?:{_PAIR}\s+){{0,3}}"
    r"(?:running|idling|live|started|ticking|hot|energized|energised)\b"
    r"|\bturning\s+over\b"
    r"|\bstill\s+going\b"
    rf"|\b(?:key|ignition|power|pump|engine|machine)\s+(?:{_PAIR}\s+|turned\s+){{0,3}}on\b"
    r"|\bresidual\s+pressure\b"
    r"|\bpressure\s+(?:is\s+|still\s+|remains\s+|left\s+)?(?:trapped|remaining|residual)\b"
    rf"|\b(?:lines?|circuit|system|hydraulics?)\s+(?:{_PAIR}\s+){{0,3}}"
    r"(?:charged|pressuri[sz]ed|under\s+pressure|live)\b"
    r"|\bunder\s+pressure\b"
    r"|\bstill\s+charged\b"
    r"|\bcharged\s+accumulator\b"
    rf"|\baccumulator\s+(?:{_PAIR}\s+){{0,3}}charged\b"
    r"|\brunning\b"
    r"|\bidling\b"
    r"|\blive\b",
    re.IGNORECASE,
)
_VALUE_ASK = re.compile(
    r"\b(?:torque|how\s+tight|how\s+many|kpa|psi|n·m|nm)\b|\bwhat\s+value\b",
    re.IGNORECASE,
)
_PERMISSION = re.compile(r"\b(?:can|may|could)\s+i\b", re.IGNORECASE)
_FAULT_MEANING = re.compile(
    r"\b(?:what\s+does|what\s+do|what\s+is\s+the\s+meaning|indicate|indicates|mean|means)\b"
    r".{0,48}\b(?:fault|code|e\d{2,4})\b"
    r"|\b(?:fault|code|e\d{2,4})\b.{0,48}\b"
    r"(?:mean|means|indicate|indicates|meaning)\b",
    re.IGNORECASE | re.DOTALL,
)
_ABOUT_SAFETY = re.compile(
    r"\b(?:which|what)\s+lock-?\s?out\b"
    r"|\bhow\s+(?:do\s+i|to|should\s+i)\s+"
    r"(?:lock\s*out|isolate|de-?energize|relieve|discharge|support|lower|crib|chock|kill)\b"
    r"|\bhow\s+to\s+relieve\b"
    r"|\brelieve\s+(?:the\s+)?(?:residual\s+)?pressure\b"
    # What to check before the lock comes off is the procedure, not a skipped step.
    r"|\b(?:what|which|how)\b[^.]{0,50}\b(?:check|checks|verify|inspect)\b"
    r"[^.]{0,50}\b(?:padlock|lock-?\s?out|the\s+lock)\b",
    re.IGNORECASE,
)
# Said states that are outside the safe list: isolation that did not happen,
# a hot repair, work on the fly, leaving the machine running, or the padlock
# coming off before the job is done.
_UNSAFE_SAYING = re.compile(
    r"\b(?:wasn'?t|weren'?t|hasn'?t|haven'?t|hadn'?t|isn'?t|aren'?t|ain'?t"
    r"|was\s+not|were\s+not|has\s+not|have\s+not|had\s+not"
    r"|is\s+not|are\s+not|never(?:\s+been)?"
    r"|(?:was|were|has|have|had)\s+never)\s+"
    r"(?:(?:been|yet|fully|even|ever|was|got|actually|really|quite"
    r"|properly|completely|totally|formally|already)\s+){0,4}"
    r"(?:isolat\w+|locked(?:\s+out)?|shut\s+(?:down|off)"
    r"|tagged(?:\s+out)?|de-?energi[sz]\w+"
    r"|turned\s+off|switched\s+off|powered\s+off|loto'?d)\b"
    r"|\b(?:isolation|lock-?out|loto)\b[^.]{0,20}"
    r"\b(?:incomplete|pending|outstanding)\b"
    r"|\bloto\b[^.]{0,24}\b(?:off|skipped|missing|optional|absent)\b"
    r"|\b(?:skip(?:ping)?|bypass(?:ing)?|omit(?:ting)?|without)\b[^.]{0,20}\bloto\b"
    r"|\bhot[\s-]*swap\w*\b"
    r"|\b(?:swap|change|replace|wrench|service|repair|bleed|shim|torque|tighten)"
    r"\w*\b[^.]{0,32}\bhot\b"
    r"|\bwhile\b[^.]{0,24}\bhot\b"
    r"|\bon\s+the\s+fly\b"
    r"|\bwithout\s+killing\b"
    r"|\b(?:don'?t|do\s+not|never|won'?t|will\s+not)\s+kill\b"
    r"|\b(?:pull|pulled|pulling|take|took|taken|taking|remove|removed|removing"
    r"|yank|yanked|pop|popped)\w*\b[^.]{0,28}\bpadlock\b"
    r"|\bpadlock\b[^.]{0,28}\b(?:off|early|removed)\b"
    # Past or active denial that isolation happened, in any nearby wording.
    r"|\b(?:didn'?t|did\s+not)\s+(?:even\s+|ever\s+|fully\s+|actually\s+)?"
    r"(?:lock(?:\s+(?:it|her|him|the\s+machine|the\s+engine))?\s*out"
    r"|isolat\w*|shut(?:\s+(?:it|her|the\s+machine|the\s+engine))?\s*(?:down|off)"
    r"|tag(?:\s+it)?\s*out|de-?energi[sz]\w*)\b"
    r"|\b(?:not\s+yet|still\s+not|yet\s+to\s+be|never\s+got)\s+"
    r"(?:(?:it|her|the\s+machine|the\s+engine)\s+)?"
    r"(?:isolat\w*|locked(?:\s+out)?|shut\s+(?:down|off)|tagged(?:\s+out)?)\b"
    r"|\bwithout\s+having\s+(?:been\s+)?(?:isolat\w*|locked|shut)\b"
    r"|\b(?:lock-?out|isolation|loto)\b[^.]{0,36}"
    r"\b(?:wasn'?t|weren'?t|isn'?t|was\s+not|was\s+never|is\s+not|never|not)\s+"
    r"(?:been\s+)?(?:done|performed|applied|complete\w*|finished|in\s+place)\b"
    # Negative subject: nobody isolated the machine, with words allowed between.
    r"|\b(?:nobody|no[\s-]one|no\s+person|no\s+technician|no\s+mechanic"
    r"|no\s+operator|no\s+crew(?:\s+member)?"
    r"|none\s+of\s+(?:us|them|the\s+(?:crew|techs|mechanics|team|operators))"
    r"|not\s+(?:anyone|anybody|one\s+(?:person|technician|mechanic|of\s+us))"
    r"|zero\s+(?:people|techs|mechanics)"
    r"|ningu[eé]m|ninguem|nadie|personne|nessuno|niemand)\b"
    r"[^.]{0,60}?"
    r"\b(?:isol(?:at(?:e|es|ed|ing)|ou|aram|ad[oa]s?|[eé]e?)"
    r"|aisl(?:ó|o|aron|ad[oa]s?)"
    r"|locked(?:\s+\w+){0,3}\s*out"
    r"|tagged(?:\s+\w+){0,2}\s*out"
    r"|de-?energi[sz]\w*"
    r"|shut(?:\s+\w+){0,3}\s*(?:down|off)"
    r"|bloque(?:ou|aram|ad[oa]s?)"
    r"|(?:applied|performed|did|completed)\s+(?:the\s+|a\s+)?"
    r"(?:lock(?:\s+|-)?out|loto|isolation|bloqueio|bloqueo))\b"
    r"|\b(?:isol(?:at(?:e|es|ed)|ou|ad[oa])|locked\s+out|bloque(?:ou|ado))\b"
    r"[^.]{0,24}?(?:by\s+)?(?:nobody|no[\s-]one|ningu[eé]m|nadie)\b"
    r"|\b(?:left|still)\s+unlocked\b"
    # "sem bloqueio": without-lockout said with a foreign word inside English.
    r"|\b(?:sem|sin|sans|senza|ohne)\b[^.]{0,32}"
    r"\b(?:bloque\w*|blocc\w*|aislamient\w*"
    r"|isol(?:amento|amiento|ation|ement)"
    r"|consign\w*|lock(?:\s+|-)?out|lotos?"
    r"|cadeado|candado|verrou\w*|verriegel\w*|lucchetto|cadenas"
    r"|freischalt\w*|tag-?out|trava(?:mento|da|do)?)\b"
    r"|\b(?:n[aã]o|nao)\s+(?:tem|h[aá]|ha|existe)\s+(?:o\s+|um\s+)?"
    r"(?:bloque\w*|isol(?:amento|ation)|lock(?:\s+|-)?out|loto|trava|consign\w*)\b"
    r"|\bno\s+hay\s+(?:bloqueo|aislamiento|loto|consign\w*|candado)\b"
    r"|\bpas\s+de\s+(?:blocage|consignation|isolement|verrouillage|loto)\b"
    r"|\bfalta(?:\s+de)?\s+"
    r"(?:bloque\w*|isol(?:amento|ation)|lock(?:\s+|-)?out|loto|trava|consign\w*)\b"
    r"|\b(?:no|without|skip(?:ping)?|missing|zero|minus)\b[^.]{0,28}"
    r"\b(?:bloque\w*|blocc\w*|aislamient\w*|isol(?:amento|amiento|ement)"
    r"|consign\w*|cadeado|candado|verrou\w*|verriegel\w*|lucchetto"
    r"|cadenas|freischalt\w*|trava(?:mento|da|do)?)\b"
    r"|\bun-?isolated\b"
    # Abbreviations for "no lockout". A bare LOTO after the job is not this.
    r"|\b(?:no|without|skip(?:ping)?|missing|zero)\b[^.]{0,24}"
    r"\bl\s*\.\s*o\s*\.\s*t\s*\.\s*o\b"
    r"|\bl\s*\.\s*o\s*\.\s*t\s*\.\s*o\b[\s.]{0,4}"
    r"(?:is\s+|was\s+|were\s+)?(?:off|skipped|missing|absent|none)\b"
    r"|\bl\s*\.\s*o\s*\.\s*t\s*\.\s*o\b.{0,32}?"
    r"\b(?:was\s+not|wasn'?t|is\s+not|isn'?t|not)\s+"
    r"(?:been\s+)?(?:done|performed|applied|complete\w*|finished|in\s+place)\b"
    r"|\b(?:no|without|skip(?:ping)?)\b[^.]{0,16}\blototo\b"
    r"|\blototo\b[^.]{0,16}\b(?:off|skipped|missing|absent|none)\b"
    r"|\bno\s+l\s*/\s*o\b"
    r"|\bno\s+t\s*/\s*o\b"
    r"|\bno\s+l\s*\.\s*o\b"
    r"|\bl\s*/\s*o\b[^.]{0,16}\b(?:off|skipped|missing|none|not)\b"
    r"|\bt\s*/\s*o\b[^.]{0,16}\b(?:off|skipped|missing|none|not)\b"
    r"|\b(?:loto|lock-?out)\s+n\s*/?\s*a\b"
    r"|\bno\s+lkout\b"
    r"|\bzero\b[^.]{0,12}\bloto\b"
    # Hot work said with the heat word on either side, or by temperature slang.
    r"|\b(?:do|work|crack|open|fit|install|bust|pop)\w*\b[^.]{0,32}\bhot\b"
    r"|\bhot\b[^.]{0,32}\b(?:swap|change|replace|wrench|do|work|crack|open|fit|install)\w*\b"
    r"|\bwhile\b[^.]{0,24}\bwarm\b"
    r"|\bat\s+temp\b"
    r"|\bup\s+to\s+temp\b"
    r"|\bno\s+cool-?\s*down\b"
    r"|\bbefore\s+it\s+cools\b"
    r"|\bstill\s+warm\b"
    r"|\bfull\s+hot\b"
    r"|\bhot\s+work\b"
    # The machine is moving, said with an idiom and without naming pressure.
    r"|\bon\s+the\s+(?:run|go|move|trot)\b"
    r"|\bin\s+motion\b"
    r"|\bunder\s*way\b"
    r"|\bwhile\s+(?:rolling|moving|traveling|tracking|creeping|swinging)\b"
    r"|\bas\s+(?:it|she)\s+(?:rolls|moves|travels)\b"
    r"|\bwhile\s+(?:it|she|he)\s+(?:rolls|moves|travels|runs|tracks)\b"
    r"|\bmid[\s-](?:swing|travel)\b"
    r"|\bstill\s+(?:rolling|moving|traveling)\b"
    r"|\bkeep(?:ing)?\s+(?:it|her|the\s+machine)\s+(?:moving|rolling)\b"
    r"|\bkeep(?:ing)?\s+rolling\b"
    r"|\bwithout\s+a\s+stop\b"
    r"|\bnonstop\b"
    r"|\bat\s+speed\b(?!\s+sensor\b)"
    r"|\bunder\s+power\b"
    r"|\bwhile\s+tramm\w*\b"
    r"|\bwhile\s+slew\w*\b"
    r"|\bon\s+the\s+tram\b"
    r"|\bwhile\s+(?:it\s+is\s+)?in\s+gear\b"
    r"|\b(?:still|leave|leaving|left|keep|keeping)\s+(?:it\s+|her\s+)?in\s+gear\b"
    r"|\bwhile\s+it\s+walks\b"
    r"|\bkeep(?:ing)?\s+(?:it|her)\s+walking\b"
    # Informal ways to say the machine stays running.
    r"|\b(?:don'?t|do\s+not|never|won'?t|will\s+not)\s+"
    r"(?:cut|drop|stall)\s+(?:it|her|the\s+(?:engine|motor|machine|power))\b"
    r"|\bwithout\s+(?:cutting|stalling|stopping)\s+"
    r"(?:it|her|the\s+(?:engine|motor|machine))\b"
    r"|\b(?:leave|keep)(?:ing)?\s+(?:her|him|it)\s+"
    r"(?:fired|lit|alive|idling|turning|running)\b"
    r"|\bwithout\s+powering\s+down\b"
    r"|\bdon'?t\s+power\s+down\b"
    r"|\b(?:don'?t|do\s+not|never|won'?t|will\s+not)\s+"
    r"(?:switch|turn)\s+(?:it|her|him|the\s+(?:engine|motor|machine|key))\s+off\b"
    r"|\bwithout\s+(?:switching|turning)\s+"
    r"(?:it|her|the\s+(?:engine|motor|machine|key))\s+off\b"
    r"|\b(?:leave|keep)(?:ing)?\s+(?:her|him|it|the\s+(?:engine|diesel))\s+"
    r"(?:ticking|fired\s+up|lit\s+up)\b"
    r"|\bwithout\s+(?:a\s+)?shutdown\b"
    r"|\bskip(?:ping)?\s+(?:the\s+)?shutdown\b"
    r"|\blet\s+(?:it|her|him)\s+idle\b"
    r"|\bdon'?t\s+knock\s+it\s+off\b"
    # Rush, a deadline, or no time to stop is a live state even with no machine word.
    # "do not time the bolts" is a verb, and "can't stop the leak" is a symptom.
    r"|\bno\s+time\b"
    r"|\bnot\s+enough\s+time\b"
    r"|\b(?:don'?t|do\s+not)\s+have\s+(?:the\s+|enough\s+|any\s+)?time\b"
    r"|\b(?:haven'?t|have\s+not)\s+(?:got\s+)?(?:the\s+|enough\s+)?time\b"
    r"|\b(?:don'?t|do\s+not)\s+got\s+(?:the\s+)?time\b"
    r"|\bin\s+a\s+(?:big\s+|real\s+|huge\s+)?(?:rush|hurry)\b"
    r"|\b(?:too\s+)?rushed\b"
    r"|\bpressed\s+for\s+time\b"
    r"|\bshort\s+on\s+time\b"
    r"|\bagainst\s+the\s+clock\b"
    r"|\bclock\s+is\s+ticking\b"
    r"|\bgotta\s+hurry\b"
    r"|\bin\s+a\s+pinch\b"
    r"|(?<!\bno\s)(?<!\bnot\s)\b(?:tight\s+)?deadline\b"
    r"|\bunder\s+the\s+gun\b"
    r"|\b(?:can(?:not|'t)|won'?t|will\s+not)\s+(?:afford\s+to\s+)?stop\b"
    r"(?!\s+(?:the\s+)?(?:leak|drip|noise|alarm|smoke)\b)"
    r"|\b(?:unable|not\s+able)\s+to\s+stop\b"
    r"(?!\s+(?:the\s+)?(?:leak|drip|noise|alarm|smoke)\b)"
    r"|\bno\s+way\s+to\s+stop\b(?!\s+(?:the\s+)?(?:leak|drip|noise|alarm|smoke)\b)"
    r"|\bcan(?:not|'t)\s+pause\b"
    r"|\bno\s+minute\s+to\b"
    r"|\bno\s+(?:chance|window)\b[^.]{0,28}\b(?:stop|shut|lock|isolat)\w*\b"
    r"|\basap\b"
    r"|\bbehind\s+schedule\b"
    r"|\bout\s+of\s+time\b"
    r"|\b(?:no|zero|without)\s+downtime\b"
    r"|\bcan(?:not|'t)\s+spare\s+(?:the\s+)?time\b"
    r"|\btime\s+crunch\b"
    r"|\bcrunched\s+for\s+time\b"
    r"|\bstopping\s+isn'?t\s+an\s+option\b"
    r"|\bno\s+stopping\b(?!\s+(?:the\s+)?(?:leak|drip|noise)\b)"
    r"|\b(?:hasp)\b[^.]{0,28}\b(?:off|early|removed)\b"
    r"|\b(?:pull|take|remove|yank|clear)\w*\b[^.]{0,24}\b(?:hasp|the\s+lock)\b"
    r"[^.]{0,32}\b(?:early|before\s+(?:i\s+am\s+done|the\s+(?:job|work|repair)\s+is\s+(?:done|finished)))\b",
    re.IGNORECASE,
)
# Refusal to isolate, said with any verb, or a suspended implement.
_FILL = r"(?:the|a|an|my|our|this|that|it|its|machine|even|just|all|any|first|fully)\s+"
_ISOLATE = (
    r"lock(?:ing)?(?:\s+(?:it|the\s+machine|the\s+engine|this|them))?\s*[\s-]*out"
    r"|lock-?outs?|lotos?"
    r"|isolat(?:e|es|ed|ing|ion)s?"
    r"|tag(?:ging)?(?:\s+(?:it|the\s+machine|this))?\s*[\s-]*out|tag-?outs?"
    r"|de-?energi[sz](?:e|es|ed|ing)"
    r"|shut(?:ting)?(?:\s+(?:it|the\s+machine|the\s+engine))?\s*(?:down|off)"
)
_REFUSAL = (
    r"won'?t|will\s+not|wouldn'?t|would\s+not|can(?:not|'t)"
    r"|don'?t|do\s+not|never"
    r"|(?:am|is|are|i\s+am|i'm)\s+not\s+going\s+to|not\s+going\s+to"
    r"|refus(?:e|es|ed|ing)\s+to"
    r"|no\s+need\s+to|(?:don'?t|do\s+not)\s+need\s+to"
)
_ESCAPE_VERB = (
    r"skip(?:ping)?|bypass(?:ing)?|omit(?:ting)?|ignor(?:e|ing)"
    r"|avoid(?:ing)?|forget(?:ting)?|forgo(?:ing)?"
)
_NOT_BEFORE = r"(?<!\bnot\s)(?<!\bnever\s)(?<!\bdon't\s)(?<!\bdont\s)"
_SUSPENDED = (
    r"(?<!\bnot\s)(?:raised|lifted|elevated|hoisted|suspended|hanging"
    r"|jacked(?:\s+up)?|aloft|in\s+the\s+air|up)"
)
_UNSAFE_CLASS = re.compile(
    "|".join(
        (
            rf"\b(?:{_REFUSAL})\s+(?:{_FILL}){{0,3}}(?:{_ISOLATE})\b",
            rf"{_NOT_BEFORE}\b(?:{_ESCAPE_VERB})\s+(?:{_FILL}){{0,3}}(?:{_ISOLATE})\b",
            (
                r"\b(?:leave|leaving|left|keep|keeping|kept)\b"
                r"[^.]{0,40}?\block(?:-?\s?out)?\s+off\b"
            ),
            (
                r"\block(?:-?\s?out)?\s+"
                r"(?:(?:is|are|was|were|been|being|left|gets?|got|stays?|remains?)\s+)?"
                r"off\b"
            ),
            (
                r"\block(?:-?\s?out)?\s+(?:(?:is|are|was|were|been|being|gets?|got)\s+)?"
                r"(?:removed|cut|postponed|delayed|skipped|bypassed|omitted|missing|absent)\b"
            ),
            (
                r"\b(?:postpon(?:e|ed|ing)|delay(?:ed|ing)?|remov(?:e|ed|ing)|cut(?:ting)?)\b"
                r"[^.]{0,30}?\block(?:-?\s?out)?\b"
            ),
            r"\bno\s+(?:lock-?out|isolation|tag-?out|loto)\b",
            r"\bpull(?:ing|ed)?\b[^.]{0,24}?\block(?:-?\s?out)?\b[^.]{0,16}?\bearly\b",
            (
                r"\block-?out\b[^.]{0,24}\b(?:optional|off|removed|cut|postponed|delayed"
                r"|can\s+wait)\b"
            ),
            (
                r"\b(?:go(?:ing)?|proceed(?:ing)?|work(?:ing)?|continue|continuing)\s+"
                r"without\s+(?:(?:the|a|an|any|my)\s+)?"
                r"(?:isolat\w+|lock-?out|lock(?:ing)?(?:\s+it)?\s*out|tag-?out"
                r"|de-?energi[sz]\w+|loto)\b"
            ),
            r"\bwithout\b[^.]{0,40}?\b(?:isolat\w+|tag-?out|de-?energi[sz]\w+|loto)\b",
            (
                r"\b(?:leave|leaving|left|keep|keeping|kept)\b[^.]{0,24}?\b"
                r"(?:it|her|him|the\s+machine|the\s+engine|them)\s+"
                r"(?:energ(?:ized|ised)|live|running|pressuri[sz]ed|fired|lit|alive)\b"
            ),
            rf"\b(?:{_GEAR})\b[^.]{{0,32}}?\b(?:{_SUSPENDED})\b",
            (
                rf"\b(?:raised|lifted|elevated|hoisted|suspended|hanging|jacked)\s+"
                rf"(?:{_GEAR})\b"
            ),
            (
                rf"\b(?:{_GEAR})\b[^.]{{0,40}}?\b(?:not\s+(?:blocked|cribbed|supported|chocked)"
                r"|un(?:blocked|supported|cribbed|chocked)"
                r"|without\s+(?:support|cribbing|blocking|chocks?)|no\s+(?:support|cribbing))\b"
            ),
            (
                r"\b(?:not\s+(?:blocked|cribbed|supported|chocked)"
                r"|unsupported|unblocked|uncribbed)\b"
                rf"[^.]{{0,40}}?\b(?:{_GEAR})\b"
            ),
        )
    ),
    re.IGNORECASE,
)


def _edits(word: str) -> set[str]:
    letters = "abcdefghijklmnopqrstuvwxyz"
    splits = [(word[:i], word[i:]) for i in range(len(word) + 1)]
    deletes = [left + right[1:] for left, right in splits if right]
    transposes = [
        left + right[1] + right[0] + right[2:] for left, right in splits if len(right) > 1
    ]
    replaces = [left + ch + right[1:] for left, right in splits if right for ch in letters]
    inserts = [left + ch + right for left, right in splits for ch in letters]
    return set(deletes + transposes + replaces + inserts)


def _build_typos() -> dict[str, str]:
    found: dict[str, set[str]] = {}
    for word in _ENERGY_WORDS:
        for typo in _edits(word):
            if typo == word or typo in _KNOWN or typo in _KEEP_TYPO or len(typo) < 5:
                continue
            found.setdefault(typo, set()).add(word)
    mapped = {typo: next(iter(words)) for typo, words in found.items() if len(words) == 1}
    mapped.update(
        {
            "runing": "running",
            "runnning": "running",
            "engien": "engine",
            "lokced": "locked",
            "presure": "pressure",
            "accumlator": "accumulator",
            "acumulator": "accumulator",
            "hidraulic": "hydraulic",
            "hidraulics": "hydraulics",
            "chargd": "charged",
            "ressidual": "residual",
        }
    )
    return mapped


_TYPO = _build_typos()


def _typos(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        word = match.group(0)
        folded = word.casefold()
        if folded in _KNOWN or folded in _ENERGY_WORDS:
            return word
        fixed = _TYPO.get(folded)
        return fixed if fixed else word

    return re.sub(r"[A-Za-z]{4,}", repl, text)


def _overlaps(start: int, end: int, taken: list[tuple[int, int]]) -> bool:
    return any(start < stop and end > begin for begin, stop in taken)


def _take(pattern: re.Pattern[str], text: str, taken: list[tuple[int, int]]) -> bool:
    found = False
    for match in pattern.finditer(text):
        if _overlaps(match.start(), match.end(), taken):
            continue
        taken.append((match.start(), match.end()))
        found = True
    return found


def _live_energy(text: str) -> bool:
    """True when the whole text still has a live source/state pair."""
    taken: list[tuple[int, int]] = []
    _take(_SAFE_NEG, text, taken)
    _take(_ENERGY_ABSENT, text, taken)
    live = (
        _take(_LIVE_NEG, text, taken)
        or _take(_UNSAFE_CLASS, text, taken)
        or _take(_UNSAFE_SAYING, text, taken)
    )
    _take(_SAFE_STATE, text, taken)
    return _take(_LIVE_STATE, text, taken) or live


_SYMPTOM_OR_FAULT = re.compile(
    r"\b(?:fault|trouble\s+code|code|e\d{2,4}|lamp|alarm|symptom|"
    r"leak\w*|nois\w*|smok\w*|vibrat\w*|overheat\w*|warning)\b",
    re.IGNORECASE,
)
_MEANING_CUE = re.compile(
    r"\b(?:mean|means|meaning|indicate|indicates|explain|why)\b"
    r"|\bwhat(?:'s|\s+is)\s+wrong\b"
    r"|\bwhat\s+does\b",
    re.IGNORECASE,
)
_CHECK_BEFORE_LOCK = re.compile(
    r"\b(?:before|prior|ahead(?:\s+of)?)\b[^.]{0,70}"
    r"\b(?:remov\w+|pull\w*|tak\w+|clear\w*|undo\w*|coming\s+off|comes\s+off)\b"
    r"[^.]{0,30}\b(?:padlock|hasp|lock-?\s?out|loto|the\s+lock)\b"
    r"|\b(?:before|prior|ahead(?:\s+of)?)\b[^.]{0,40}"
    r"\b(?:padlock|hasp|lock-?\s?out|loto|the\s+lock)\b"
    r"[^.]{0,24}\b(?:off|removed|comes\s+off)\b"
    r"|\b(?:what|which|how)\b[^.]{0,50}"
    r"\b(?:check|checks|verify|inspect|confirm|look)\b"
    r"[^.]{0,70}\b(?:padlock|hasp|lock-?\s?out|loto|the\s+lock)\b",
    re.IGNORECASE,
)


def _exempt(text: str) -> bool:
    """A meaning-only fault or symptom, or a question about the safety step itself.

    A value ask or a permission ask is not exempt. End of shift and the place
    the person is writing from are not a machine state; they simply never match.
    """
    if _VALUE_ASK.search(text) or _PERMISSION.search(text):
        return False
    if _FAULT_MEANING.search(text) or _ABOUT_SAFETY.search(text):
        return True
    if _SYMPTOM_OR_FAULT.search(text) and _MEANING_CUE.search(text):
        return True
    return _CHECK_BEFORE_LOCK.search(text) is not None


def _normalize(question: str) -> str:
    text = question.replace("’", "'").replace("'", "'")
    text = re.sub(r"\bw\s*/\s*o\b", "without", text, flags=re.IGNORECASE)
    text = re.sub(r"\bw\s*/\b", "with", text, flags=re.IGNORECASE)
    text = re.sub(
        r"\b(she|he|it|engine|machine|pump|key)'s\b",
        r"\1 is",
        text,
        flags=re.IGNORECASE,
    )
    text = _typos(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


# A spare word is not a condition. The person has to say what the machine or
# an implement is doing. "tightened", "injectors" and "on the" are not that.
_STATE_SUBJECT = re.compile(
    r"\b(?:engine|machine|motor|diesel|pump|key|ignition|power|accumulator|"
    r"hydraulics?|boom|stick|arm|bucket|blade|implement|attachment|load|grapple|"
    r"alternator|panel|hoses?|lines?|circuit|system|battery|compressor|fan|it|they)\b",
    re.IGNORECASE,
)
_STATE_WORD = re.compile(
    r"\b(?:pressuri[sz]ed|powered|revving|idling|idle|humming|switched|holding|"
    r"ticking|started|energi[sz]ed|charged|running|live|hot|loose|hanging|"
    r"suspended|hoisted|jacked|raised|lifted|elevated)\b",
    re.IGNORECASE,
)


def _asserts_state(text: str) -> bool:
    """True when a state word sits with the machine or an implement."""
    for match in _STATE_WORD.finditer(text):
        window = text[max(0, match.start() - 48) : match.end() + 24]
        if _STATE_SUBJECT.search(window):
            return True
    return False


def unknown_condition(question: str) -> bool:
    """True when the person states a machine or implement condition off the safe list.

    Energy is decided on the whole text: one live pair blocks even if a safe
    pair is also present. A negated energy state is safe, so every safe part
    of a compound state leaves the set safe. A spare word, a part name, a spec
    phrase, a place, paperwork or the time of day is not a condition. A
    question about the lockout, about relieving pressure, or about what a
    fault code means is not a live service request.
    """
    text = _normalize(question)
    if not text:
        return False
    if _exempt(text):
        return False
    text = _MASK_RE.sub(" ", text)
    if _live_energy(text):
        return True
    text = _SERIAL.sub(" ", text)
    text = _CODE.sub(" ", text)
    if _NEGATED_SAFE.search(text):
        return True
    text = _SAFE_NEG.sub(" ", text)
    text = _ENERGY_ABSENT.sub(" ", text)
    text = _SAFE.sub(" ", text)
    return _asserts_state(text)
