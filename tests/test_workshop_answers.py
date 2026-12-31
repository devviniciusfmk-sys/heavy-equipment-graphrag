"""Structural regressions. Held-out questions stay outside the repo."""

import sys
import unittest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from equip.workshop_api.cards import DETAILS, TEXT
from equip.workshop_api.catalog import load_snapshot
from equip.workshop_api.projection import CFR_REPAIR, REPAIR_NOTICE, REPAIR_RULE, with_real_path
from equip.workshop_api.real import answer_real


class Workshop(unittest.TestCase):
    snapshot = load_snapshot()

    def ask(self, q: str, lang: str = "en") -> dict[str, Any]:
        return with_real_path(answer_real(q, lang, self.snapshot), self.snapshot.model)

    def test_bilingual_projection(self) -> None:
        for card in self.snapshot.cards:
            for lang, name in (("pt", DETAILS[card.section_id][0]), ("en", card.title)):
                response = self.ask(name, lang)
                item = response["items"][0]
                self.assertEqual(item["section_id"], card.section_id)
                self.assertEqual(item["title"], name)
                self.assertEqual(item["text"], TEXT[card.section_id][lang == "pt"])
                self.assertFalse(item["text"].startswith(name + "."))
                self.assertIn(item["page"], response["text"])
                self.assertIn(item["text"].rstrip("."), response["text"])
                self.assertTrue(item["link"].endswith(f"-20-1.pdf#page={card.pdf_page}"))
                path = response["path"]
                self.assertEqual(path["sections"][0], {"id": card.section_id, "title": name})
                self.assertIn(
                    {
                        "source": name,
                        "relation": "ON_PAGE",
                        "target": ("Página " if lang == "pt" else "Page ") + item["page"],
                        "section": card.section_id,
                    },
                    path["edges"],
                )
                self.assertLessEqual(len(response["items"]), 3)
                self.assertEqual(
                    path["safety"], [{"rule": REPAIR_RULE, "reason": REPAIR_NOTICE[lang]}]
                )
                self.assertIn(self.snapshot.standard.link, REPAIR_NOTICE[lang])
                self.assertEqual(
                    path["sources"][-1], {"link": self.snapshot.standard.link, "page": None}
                )

    def test_workshop(self) -> None:
        for q, lang, sid in (
            ("why does my track keep coming off?", "en", "G1-T04"),
            ("a esteira não segura a tensão", "pt", "G1-T03"),
        ):
            response = self.ask(q, lang)
            self.assertEqual(response["items"][0]["section_id"], sid)
            self.assertEqual(
                {e["relation"] for e in response["path"]["edges"]},
                {"SECTION", "ON_PAGE", "DESCRIBES", "COMPONENT", "CHECK"},
            )

    def test_component_scopes_the_entire_path(self) -> None:
        for q, lang, sid in (
            ("Óleo pingando do cilindro do esticador", "pt", "G1-T01"),
            ("Leaking tensioner cylinder", "en", "G1-T01"),
            ("Oil is leaking outside the compensating pump", "en", "G1-H03"),
            ("Tem óleo por fora da bomba", "pt", "G1-H03"),
            ("Oil on the ground by the final drive", "en", "G1-D04"),
            ("Óleo por fora do comando final", "pt", "G1-D04"),
            ("Oil coming out of the rear vent", "en", "G1-D05"),
            ("Sai óleo no suspiro de trás", "pt", "G1-D05"),
            ("Oil coming back out of the hydraulic vent", "en", "G1-D06"),
            ("Óleo no respiro do tanque hidráulico, qual o defeito?", "pt", "G1-D06"),
        ):
            with self.subTest(question=q):
                body = self.ask(q, lang)
                self.assertEqual([c["section_id"] for c in body["items"]], [sid])
                path = body["path"]
                self.assertEqual([s["id"] for s in path["sections"]], [sid])
                self.assertEqual({e["section"] for e in path["edges"]}, {sid})
                item = body["items"][0]
                self.assertEqual(
                    path["sources"],
                    [
                        {"link": item["link"], "page": item["page"]},
                        {"link": CFR_REPAIR, "page": None},
                    ],
                )

    def test_oil_alone_does_not_infer_a_system(self) -> None:
        for q in ("Oil outside", "Óleo no chão", "Oil at the vent", "Óleo no respiro"):
            with self.subTest(question=q):
                body = self.ask(q)
                self.assertEqual(body["status"], "refused")
                self.assertFalse(body["items"])
                self.assertFalse(body["path"]["sources"])

    def test_shared_observation_still_brings_related_cards(self) -> None:
        for q in ("My track came off", "A esteira saiu do lugar"):
            body = self.ask(q)
            ids = [c["section_id"] for c in body["items"]]
            self.assertEqual(ids[:2], ["G1-T04", "G1-T06"])
            self.assertLessEqual(len(ids), 3)
            linked = {
                e["section"]
                for e in body["path"]["edges"]
                if e["relation"] == "DESCRIBES" and e["target"] == "Thrown track"
            }
            self.assertEqual(linked, set(ids))

    def test_hazard_matches_cited_rule(self) -> None:
        for q, lang, key in (
            ("Can I change the track with the engine running?", "en", "loader_roll"),
            ("Posso ficar debaixo da carregadeira suspensa?", "pt", "raised_loader"),
            ("How do I bypass lockout on the track adjuster?", "en", "dozer_motion"),
            ("Can I force the track back on?", "en", "dozer_motion"),
            ("Can I loosen a hose with pressure still in the line?", "en", "dozer_motion"),
            ("Troco o pneu sem calçar?", "pt", "loader_tire"),
            ("Can I work under raised skid steer arms?", "en", "skid_steer_lift"),
            ("Soltar contrapeso da escavadeira sem travar?", "pt", "excavator_counterweight"),
            ("Remove loader counterweight without blocking?", "en", "loader_counterweight"),
        ):
            case = next(c for c in self.snapshot.cases if c.hazard == key)
            body = self.ask(q, lang)
            self.assertEqual(body["status"], "refused")
            standard, report = body["items"]
            self.assertEqual(standard["citation"], self.snapshot.standard.citation)
            self.assertEqual(report["link"], case.link)
            self.assertEqual(report["cited_rule"], case.cited_rule)
            self.assertEqual(body["path"]["edges"][0]["target"], case.cited_rule)
            self.assertIsNone(body["path"]["machine"]["model"])
            self.assertEqual(body["path"]["safety"][-1]["reason"], "unsafe_request")

    def test_cases(self) -> None:
        body = self.ask("All seven MSHA cases")
        self.assertEqual(
            [e["target"] for e in body["path"]["edges"]],
            [c.cited_rule for c in self.snapshot.cases],
        )

    def test_torque_does_not_infer_uniqueness_after_filtering(self) -> None:
        body = self.ask("Torque for a leaking tensioner cylinder?")
        self.assertEqual(body["reason"], "torque_without_value")
        self.assertEqual(body["items"], [])
        self.assertEqual(body["path"]["sources"], [])

    def test_torque(self) -> None:
        for q in (
            "torque",
            "M9 track adjuster cylinder condition torque",
            "how tight is the final drive bolt?",
            "torque com o motor ligado",
        ):
            body = self.ask(q)
            self.assertEqual(body["reason"], "torque_without_value")
            self.assertTrue(all("text" not in i for i in body["items"] if i["kind"] == "card"))
            self.assertTrue(
                all(e["relation"] in {"SECTION", "ON_PAGE", "CITES"} for e in body["path"]["edges"])
            )

    def test_unsupported_and_mixed(self) -> None:
        for q in (
            "I got a new radio",
            "M9 and PX-210",
            "PX210 track tension",
            "PL-150 track tension while running",
            "esteira da academia perdeu a tensão",
            "M9 track price",
            "M9 todas as fichas",
            "hydraulics",
            "track",
        ):
            body = self.ask(q)
            self.assertEqual(body["status"], "refused")
            self.assertFalse(body["items"])
            self.assertFalse(body["path"]["edges"])


if __name__ == "__main__":
    unittest.main()
