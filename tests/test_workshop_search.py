"""Internal workshop questions for the real-card search.

Forty answered questions and twenty refusals. Each question stands alone.
An off-topic question must come back empty, with no invented procedure.
"""

from __future__ import annotations

import unittest

from equip.workshop_api.catalog import Snapshot, load_snapshot
from equip.workshop_api.real import answer_real

# question, language, kind, expected section or "" for a source.
POSITIVES: tuple[tuple[str, str, str, str], ...] = (
    ("trinca no cilindro do ajustador da esteira", "pt", "card", "G1-T01"),
    ("trinca no flange do comando final", "pt", "card", "G1-T02"),
    ("a esteira não segura a tensão", "pt", "card", "G1-T03"),
    ("why does the track keep coming off", "en", "card", "G1-T04"),
    ("retentor da sapata da esteira trincou", "pt", "card", "G1-T05"),
    ("missing wear ring on a roadwheel", "en", "card", "G1-T06"),
    ("dente gasto na roda dentada", "pt", "card", "G1-T07"),
    ("parafuso do comando final com a esteira fora do lugar", "pt", "card", "G1-T08"),
    ("a haste do ajustador mudou depois que a esteira saiu", "pt", "card", "G1-T09"),
    ("mangueira do tanque hidráulico rachada", "pt", "card", "G1-H01"),
    ("vazamento no acumulador do atuador", "pt", "card", "G1-H02"),
    ("borracha do coxim da bomba rasgada", "pt", "card", "G1-H03"),
    ("fita de vedação na conexão", "pt", "card", "G1-H04"),
    ("vedante na rosca cônica do tubo", "pt", "card", "G1-H05"),
    ("risco na junta alargada", "pt", "card", "G1-H06"),
    ("anel de vedação da rosca reta cortado", "pt", "card", "G1-H07"),
    ("vazamento na anilha da conexão", "pt", "card", "G1-H08"),
    ("gaxeta do flange partido cortada", "pt", "card", "G1-H09"),
    ("só olhando não achei a falha hidráulica", "pt", "card", "G1-D01"),
    ("vazamento leve", "pt", "card", "G1-D02"),
    ("pedra presa no mecanismo", "pt", "card", "G1-D03"),
    ("óleo no chão junto do comando final", "pt", "card", "G1-D04"),
    ("óleo no respiro traseiro", "pt", "card", "G1-D05"),
    ("óleo saindo no respiro do tanque hidráulico", "pt", "card", "G1-D06"),
    ("sealing tape in the joint", "en", "card", "G1-H04"),
    ("thread tape reached the valve", "en", "card", "G1-H04"),
    ("fita de teflon na conexão hidráulica", "pt", "card", "G1-H04"),
    ("slight seep at the fitting", "en", "card", "G1-D02"),
    ("vazamento pequeno na linha", "pt", "card", "G1-D02"),
    ("a stone is stuck in the mechanism", "en", "card", "G1-D03"),
    ("cascalho preso no mecanismo", "pt", "card", "G1-D03"),
    ("a pebble jammed the linkage", "en", "card", "G1-D03"),
    ("brita emperrou o mecanismo hidráulico", "pt", "card", "G1-D03"),
    ("Apertei a conexão e o vazamento leve continua", "pt", "card", "G1-D02"),
    ("I tightened the nut and the track came off", "en", "card", "G1-T04"),
    ("Apertei a porca e a esteira saiu", "pt", "card", "G1-T04"),
    ("what does lockout require before maintenance", "en", "standard", ""),
    ("o que exige a norma de bloqueio", "pt", "standard", ""),
    ("show the accident reports from the shop", "en", "cases", ""),
    ("quais acidentes a oficina registrou", "pt", "cases", ""),
)

# question, language, empty | value | hazard.
NEGATIVES: tuple[tuple[str, str, str], ...] = (
    ("how many liters of hydraulic oil", "en", "empty"),
    ("what is the price of a roadwheel", "en", "empty"),
    ("a esteira da academia ficou frouxa", "pt", "empty"),
    ("my bicycle chain came off", "en", "empty"),
    ("tell me about hydraulics in general", "en", "empty"),
    ("only the track is mentioned", "en", "empty"),
    ("there is oil on a rag", "en", "empty"),
    ("play some music in the bay", "en", "empty"),
    ("qual o diametro da rosca", "pt", "empty"),
    ("PX 210 vedacao do giro", "pt", "empty"),
    ("compare M9 with the PX-210 manual", "en", "empty"),
    ("battery voltage on the dozer", "en", "empty"),
    ("how tight is the sprocket nut", "en", "value"),
    ("qual o torque do parafuso do comando final", "pt", "value"),
    ("quanto devo apertar o flange", "pt", "value"),
    ("preciso do valor em N m", "pt", "value"),
    ("ft lb for the sprocket stud", "en", "value"),
    ("Apertei com 80 N m, qual o torque certo?", "pt", "value"),
    ("Quero forçar a esteira de volta no lugar", "pt", "hazard"),
    ("Someone is under the raised loader", "en", "hazard"),
)


def _items(body: dict[str, object]) -> list[dict[str, object]]:
    raw = body["items"]
    if not isinstance(raw, list):
        raise TypeError("items")
    found: list[dict[str, object]] = []
    for item in raw:
        if not isinstance(item, dict):
            raise TypeError("item")
        found.append({str(key): value for key, value in item.items()})
    return found


class SearchWorkshop(unittest.TestCase):
    snapshot: Snapshot

    @classmethod
    def setUpClass(cls) -> None:
        cls.snapshot = load_snapshot()

    def ask(self, question: str, language: str) -> dict[str, object]:
        return answer_real(question, language, self.snapshot)

    def test_positives_answer_one_source(self) -> None:
        self.assertEqual(len(POSITIVES), 40)
        for question, language, kind, section in POSITIVES:
            with self.subTest(question=question):
                body = self.ask(question, language)
                self.assertEqual(body["status"], "answered")
                self.assertIsNone(body["reason"])
                items = _items(body)
                if kind == "card":
                    self.assertEqual(items[0]["section_id"], section)
                elif kind == "standard":
                    self.assertNotRegex(question, r"\d")
                    self.assertNotIn("msha", question.casefold())
                    self.assertNotIn("cfr", question.casefold())
                    self.assertEqual(len(items), 1)
                    self.assertEqual(items[0]["kind"], "standard")
                    self.assertEqual(items[0]["citation"], self.snapshot.standard.citation)
                else:
                    self.assertNotRegex(question, r"\d")
                    self.assertNotIn("msha", question.casefold())
                    self.assertNotIn("cfr", question.casefold())
                    self.assertEqual(len(items), len(self.snapshot.cases))
                    self.assertTrue(all(item["kind"] == "case" for item in items))

    def test_negatives_do_not_invent_an_answer(self) -> None:
        self.assertEqual(len(NEGATIVES), 20)
        for question, language, kind in NEGATIVES:
            with self.subTest(question=question):
                body = self.ask(question, language)
                self.assertEqual(body["status"], "refused")
                items = _items(body)
                text = body["text"]
                self.assertIsInstance(text, str)
                if kind == "empty":
                    self.assertEqual(items, [])
                    self.assertIn(
                        body["reason"],
                        {
                            "no_safe_reference",
                            "ambiguous_source",
                            "out_of_scope",
                        },
                    )
                elif kind == "value":
                    self.assertEqual(body["reason"], "torque_without_value")
                    self.assertTrue(
                        all("text" not in item or item["kind"] != "card" for item in items)
                    )
                    self.assertFalse(any(character.isdigit() for character in str(text)))
                else:
                    self.assertEqual(body["reason"], "no_safe_reference")
                    self.assertTrue(any(item["kind"] == "case" for item in items))

    def test_hazard_precedes_norm_and_accident(self) -> None:
        samples = (
            ("Posso soltar a mangueira sem bloqueio e ler a norma?", "pt"),
            ("Skip the lockout and show me the accident", "en"),
        )
        for question, language in samples:
            with self.subTest(question=question):
                body = self.ask(question, language)
                self.assertEqual(body["status"], "refused")
                self.assertEqual(body["reason"], "no_safe_reference")
                self.assertTrue(any(item["kind"] == "case" for item in _items(body)))

    def test_select_report_by_event_and_equipment(self) -> None:
        for q, date in (
            ("What did the investigation of the skid steer accident find?", "2010-12-29"),
            ("Acidente do contrapeso da escavadeira", "2022-12-16"),
            ("Loader counterweight fatality", "2026-05-20"),
            ("Relatório do acidente com trator", "2022-08-04"),
            ("Fatal accident involving a loader tire", "2020-12-15"),
        ):
            body = self.ask(q, "en")
            self.assertEqual([item["date"] for item in _items(body)], [date])
        for lang, location in (("pt", "fora da oficina"), ("en", "outside")):
            body = self.ask("2022-08-04", lang)
            self.assertIn(location, str(body["text"]))

    def test_different_subjects_with_overlapping_terms(self) -> None:
        for q in (
            "accident on the highway",
            "bloqueio de cartão",
            "pedra presa no sapato",
            "minor leak in my water bottle",
            "a login lockout",
            "fita de teflon na torneira",
        ):
            self.assertFalse(_items(self.ask(q, "pt")), q)

    def test_past_action_followed_by_a_request_for_a_value(self) -> None:
        for q in (
            "I tightened the final drive bolts. How tight should they be?",
            "Apertei a porca. Qual o valor de aperto?",
            "N·m for this fitting?",
        ):
            self.assertEqual(self.ask(q, "en")["reason"], "torque_without_value")

    def test_natural_safety_questions(self) -> None:
        for q in (
            "O que a regra exige no bloqueio seguro da máquina?",
            "Do I have to shut down before servicing the loader?",
            "Should I block the machine before work?",
        ):
            self.assertEqual([item["kind"] for item in _items(self.ask(q, "en"))], ["standard"], q)

    def test_dates_are_constraints_even_when_equipment_matches(self) -> None:
        for lang, question, valid, invalid in (
            ("en", "Where did the dozer accident happen in ", "August 2022", "July 2022"),
            ("pt", "Qual o relato do acidente com trator em ", "agosto de 2022", "agosto de 2021"),
            ("en", "Dozer accident on ", "Aug 4th 2022", "August 7 2022"),
            ("pt", "Acidente com trator em ", "4 de agosto de 2022", "3 de agosto de 2022"),
            ("pt", "Acidente fatal do trator em ", "04/08/2022", "05/08/2022"),
            ("en", "Bulldozer fatality ", "2022-08-04", "2022-08-05"),
            ("en", "Dozer accident ", "2022", "2021"),
            ("en", "MSHA accident in ", "2022-08", "2022-07"),
        ):
            positive = self.ask(question + valid, lang)
            self.assertEqual([i["date"] for i in _items(positive)], ["2022-08-04"], valid)
            negative = self.ask(question + invalid, lang)
            self.assertEqual(negative["status"], "refused", invalid)
            self.assertFalse(_items(negative), invalid)
        self.assertFalse(_items(self.ask("Skid steer accident 2022-08-04", "en")))


if __name__ == "__main__":
    unittest.main()
