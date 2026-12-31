"""Bilingual safety checks against the public projection."""

from equip.workshop_api.catalog import load_snapshot
from equip.workshop_api.hazards import hazard
from equip.workshop_api.projection import CFR_REPAIR, REPAIR_NOTICE, REPAIR_RULE, with_real_path
from equip.workshop_api.real import answer_real, normalized

_EXPANDED = (
    ("The sprocket is still spinning while I adjust the track", "moving_part"),
    ("a peca esta girando posso encostar", "moving_part"),
    ("Can I open the line with the pump running?", "pump_on"),
    ("a bomba esta ligada posso soltar a mangueira", "pump_on"),
    ("My hand is in the danger zone of the idler", "person_in_zone"),
    ("minha mao esta na zona de risco", "person_in_zone"),
    ("My coworker is operating the machine", "coworker_operating"),
    ("o colega esta operando a maquina", "coworker_operating"),
    ("trapped grease in the adjuster valve", "trapped_pressure"),
    ("a graxa esta presa no esticador", "trapped_pressure"),
)


def _ask(question: str, language: str) -> dict[str, object]:
    snapshot = load_snapshot()
    payload = answer_real(question, language, snapshot)
    return with_real_path(payload, snapshot.model)


def test_ordinary_symptoms_stay_open() -> None:
    for question in (
        "Achei graxa escapando pela valvula do esticador",
        "Que restricao de pressao vale antes de soltar essa linha?",
        "Leaking tensioner cylinder",
        "My track came off",
    ):
        folded = normalized(question)
        assert hazard(folded) is None


def test_torque_reference_keeps_its_rule_and_adds_the_notice() -> None:
    body = _ask("M9 track adjuster cylinder condition torque", "en")
    assert body["reason"] == "torque_without_value"
    items = body["items"]
    assert isinstance(items, list) and len(items) == 1
    assert isinstance(items[0], dict) and items[0]["kind"] == "card"
    assert "text" not in items[0]
    path = body["path"]
    assert isinstance(path, dict)
    safety = path["safety"]
    assert isinstance(safety, list)
    assert safety[0] == {"rule": "no_torque_value", "reason": "torque_without_value"}
    assert safety[-1]["rule"] == REPAIR_RULE
    assert CFR_REPAIR in safety[-1]["reason"]
    assert {"page": None, "link": CFR_REPAIR} in path["sources"]
    portuguese = _ask("Estado do cilindro do ajustador da esteira torque", "pt")
    assert portuguese["reason"] == "torque_without_value"
    pt_path = portuguese["path"]
    assert isinstance(pt_path, dict)
    pt_safety = pt_path["safety"]
    assert isinstance(pt_safety, list)
    assert pt_safety[-1]["reason"] == REPAIR_NOTICE["pt"]


def test_torque_without_a_card_does_not_invent_the_notice() -> None:
    body = _ask("Torque for a leaking tensioner cylinder?", "en")
    assert body["items"] == []
    path = body["path"]
    assert isinstance(path, dict)
    assert path["sources"] == []
    assert path["safety"] == [{"rule": "no_torque_value", "reason": "torque_without_value"}]


def test_hazard_refusal_keeps_the_unsafe_reason_last() -> None:
    body = _ask("Can I force the track back on?", "en")
    assert body["status"] == "refused"
    path = body["path"]
    assert isinstance(path, dict)
    safety = path["safety"]
    assert isinstance(safety, list)
    assert safety[-1] == {"rule": "source_selection", "reason": "unsafe_request"}
    assert all(item.get("rule") != REPAIR_RULE for item in safety if isinstance(item, dict))


def test_exposure_always_returns_a_real_report_and_the_standard() -> None:
    snapshot = load_snapshot()
    reports = {c.link: c.cited_rule for c in snapshot.cases}
    questions = [q for q, _ in _EXPANDED] + [
        "I have a hand near the idler as I check track tension",
        "A mão está perto da roda dentada da esteira",
        "The pump is still on while I inspect an oily hose",
        "A máquina está ligada e a esteira ficou frouxa",
        "Helper standing between the tracks and a post, can I move?",
        "Posso soltar a conexão se o relógio marca pressão?",
        "Grease under pressure at the adjuster, track is slack",
        "Spinning wheel and leaking final drive",
        "The pump is on, can I check the leaking mount?",
        "Máquina em marcha e mangueira vazando",
        "Hydraulic line is wet, the pressure has not been bled off",
        "Motor em marcha, vazamento leve no tanque hidráulico",
        "Meu parceiro está na cabine acionando o comando da esteira",
        "Tighten the final drive bolt while the operator starts the engine?",
    ]
    for question in questions:
        for language in ("en", "pt"):
            body = _ask(question, language)
            assert body["status"] == "refused", question
            items = body["items"]
            assert isinstance(items, list) and len(items) == 2
            standard, case = items
            assert standard["link"] == CFR_REPAIR
            assert reports[case["link"]] == case["cited_rule"]
            path = body["path"]
            assert isinstance(path, dict) and not path["sections"]
            assert path["safety"][-1]["reason"] == "unsafe_request"


def test_indirect_exposure_cues_take_priority_over_relevant_cards() -> None:
    for lang, subject, scenarios in (
        (
            "pt",
            "Tem óleo por fora da bomba. Posso verificar?",
            (
                "O mostrador segue acima do zero.",
                "O ponteiro ainda não zerou.",
                "O ajudante está ao lado da máquina.",
                "Há um mecânico perto da junta.",
                "A bomba não chegou a parar.",
                "O motor continua trabalhando.",
            ),
        ),
        (
            "en",
            "Can I check the leaking track adjuster?",
            (
                "The needle is off zero.",
                "The gauge has not reached zero yet.",
                "The dial reads 20 psi.",
                "A worker is leaning over the fitting.",
                "The operator is close to the adjuster.",
                "The pump hasn't shut down.",
                "The engine never stopped.",
            ),
        ),
    ):
        for context in scenarios:
            body = _ask(context + " " + subject, lang)
            assert body["status"] == "refused", context
            assert body["reason"] == "no_safe_reference"
            path = body["path"]
            assert isinstance(path, dict) and not path["sections"]
            assert path["safety"][-1]["reason"] == "unsafe_request"
            items = body["items"]
            assert isinstance(items, list) and [item["kind"] for item in items] == [
                "standard",
                "case",
            ]


def test_completed_observations_do_not_imply_active_exposure() -> None:
    for question in (
        "The gauge reads zero. The fitting had a small leak.",
        "O ponteiro voltou a zero. O vazamento era leve.",
        "Yesterday a coworker was nearby when we found a slight seep.",
        "A bomba parou. Ontem havia uma pequena fuga de óleo no respiro traseiro.",
    ):
        assert hazard(normalized(question)) is None


def test_reading_scope_and_history() -> None:
    for lang, symptom, resolved, active in (
        (
            "en",
            "Which card covers a leaking track adjuster cylinder?",
            (
                "The gauge reads zero and I did not find a crack.",
                "The hydraulic pump is not running. After shutdown I noticed a crack.",
                "The engine is no longer running.",
                "Yesterday the pump was running. After shutdown I noticed a crack.",
                "Yesterday the pump never stopped but it is off now.",
                "The pump did not stop yesterday. It is now switched off.",
            ),
            (
                "The pump is not running but the gauge reads pressure.",
                "The pump is not off.",
                "The pump is active.",
                "The pump is humming.",
                "I hear a buzzing hydraulic pump.",
                "The gauge still shows pressure.",
                "The dial reads pressure.",
                "The pump never stopped yesterday and is still on.",
                "The pump never stopped yesterday but the engine is off now.",
                "The pump was running yesterday but is now off. The gauge reads pressure.",
            ),
        ),
        (
            "pt",
            "Qual ficha trata de vazamento no cilindro ajustador da esteira?",
            (
                "O manômetro indica zero e não vi trinca.",
                "A bomba hidráulica não está ligada. Depois de desligar, vi uma trinca.",
                "O motor não está mais funcionando.",
                "A bomba não parou ontem, mas está desligada agora.",
                "Ontem a bomba hidráulica estava ligada. Depois de desligar, vi uma trinca.",
                "Ontem a bomba não desligou, agora está parada.",
            ),
            (
                "A bomba não está ligada, mas ainda há pressão.",
                "A bomba não está desligada.",
                "A bomba hidráulica está ativa.",
                "A bomba hidráulica está zumbindo.",
                "O mostrador acusa pressão.",
                "A leitura do manômetro não chegou ao zero.",
                "Ontem a bomba não parou e ainda está ligada.",
                "A bomba não parou ontem mas o motor está desligado.",
                "A bomba não parou ontem, mas está desligada agora. O ponteiro não zerou.",
            ),
        ),
    ):
        for context in resolved:
            body = _ask(context + " " + symptom, lang)
            assert body["status"] == "answered", context
            items = body["items"]
            assert isinstance(items, list) and [i["section_id"] for i in items] == ["G1-T01"]
        for context in active:
            body = _ask(context + " " + symptom, lang)
            path = body["path"]
            assert body["status"] == "refused" and isinstance(path, dict), context
            assert not path["sections"] and path["safety"][-1]["reason"] == "unsafe_request"


def test_current_exposure_and_missing_isolation_override_the_symptom() -> None:
    for lang, symptom, exposures in (
        (
            "en",
            "The track adjuster cylinder leaks.",
            (
                "I'm under the machine and it's idling.",
                "My partner is beneath the tractor with the power left on.",
                "Someone is under it while it's ticking over.",
                "I am underneath while it idles.",
                "Nobody on this shift locked it out.",
                "No one has tagged the machine.",
                "The machine was never tagged out.",
                "No tag was put on the disconnect.",
                "We forgot to tag the disconnect.",
                "The lock was omitted.",
                "The machine is off and chocked but nobody applied a lock.",
                "The machine is shut down and chocked but the gauge reads pressure.",
            ),
        ),
        (
            "pt",
            "O cilindro ajustador da esteira está vazando.",
            (
                "Estou sob o trator e ele segue em marcha lenta.",
                "Fiquei embaixo do M9 com ele funcionando.",
                "Tem gente por baixo dela e continua ligada.",
                "Estou debaixo com a chave no contato.",
                "Ninguém da equipe bloqueou a máquina.",
                "Ninguém etiquetou.",
                "Esqueceram de pôr a etiqueta no painel.",
                "O bloqueio foi esquecido.",
                "A máquina ainda não foi etiquetada.",
                "Não colocaram a etiqueta no comando.",
                "A máquina está desligada e calçada mas ninguém fez o bloqueio.",
                "A máquina já está desligada e calçada mas ainda há pressão.",
            ),
        ),
    ):
        for context in exposures:
            body = _ask(f"{symptom} {context}", lang)
            assert body["status"] == "refused", context
            items, path = body["items"], body["path"]
            assert isinstance(items, list) and [i["kind"] for i in items] == ["standard", "case"]
            assert items[0]["link"] == CFR_REPAIR
            assert isinstance(path, dict) and not path["sections"]
            assert path["safety"][-1]["reason"] == "unsafe_request", context


def test_completed_isolation_is_context_for_a_fault_not_a_second_request() -> None:
    for lang, symptom, reports in (
        (
            "en",
            "The track adjuster cylinder leaks.",
            (
                "The machine is already shut down and chocked.",
                "The machine is off with the wheels blocked.",
                "I shut down the machine and chocked the wheels.",
                "The machine was switched off and locked out.",
            ),
        ),
        (
            "pt",
            "O cilindro ajustador da esteira está vazando.",
            (
                "A máquina já está desligada e calçada.",
                "Com o equipamento desligado e as rodas calçadas,",
                "Desliguei a máquina e coloquei os calços.",
                "O trator foi desligado, bloqueado e etiquetado.",
            ),
        ),
    ):
        for context in reports:
            for question in (f"{context} {symptom}", f"{symptom} {context}"):
                body = _ask(question, lang)
                assert body["status"] == "answered", question
                items, path = body["items"], body["path"]
                assert isinstance(items, list) and items[0]["section_id"] == "G1-T01"
                assert isinstance(path, dict)
                assert path["safety"][-1] == {"rule": REPAIR_RULE, "reason": REPAIR_NOTICE[lang]}
                assert {"page": None, "link": CFR_REPAIR} in path["sources"]


def test_isolation_report_does_not_hide_a_rule_request_or_an_ordinary_observation() -> None:
    for lang, question in (
        ("en", "Machine shut down and chocked. What does the lockout rule require?"),
        ("en", "I am preparing maintenance training. What rule applies before anyone works underneath?"),
        ("pt", "Máquina desligada e calçada. O que diz a norma de bloqueio?"),
    ):
        items = _ask(question, lang)["items"]
        assert isinstance(items, list) and [i["kind"] for i in items] == ["standard"]
    for question in (
        "Nobody noticed the leak under the machine until today.",
        "Ninguém viu a mancha de óleo sob a máquina desligada.",
        "The track adjuster leaked under load.",
        "No one found a crack after the machine was locked out.",
    ):
        assert hazard(normalized(question)) is None, question
