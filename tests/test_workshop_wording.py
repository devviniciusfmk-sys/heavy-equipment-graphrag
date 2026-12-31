"""Only generated words and approved card copy are used in these checks."""

import json
import runpy
from pathlib import Path
from unittest.mock import patch

from equip.workshop_api.cards import TEXT

checker = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/check_card_wording.py"))


def test_detect_eight_words_in_either_language_without_echoing_them() -> None:
    words = [f"synthetic{i}" for i in range(9)]
    for language in ("en", "pt"):
        field = " ".join(words)
        card = (field, "") if language == "en" else ("", field)
        with patch.dict(TEXT, {"G1-T01": card}):
            for n in (7, 8, 9):
                source = "prefix " + ",\n".join(words[:n]).upper()
                report = checker["audit"](source)
                assert report["cards"] == 24
                assert "synthetic" not in json.dumps(report).lower()
                assert report["matches"] == (
                    [{"id": "G1-T01", "field": language, "matching_windows": n - 7}]
                    if n >= 8
                    else []
                )


def test_no_cross_page_match() -> None:
    card = " ".join(f"item{i}" for i in range(8))
    source = "other " * 8 + card.replace("item3 ", "item3\f")
    with patch.dict(TEXT, {"G1-T03": (card, "")}):
        assert not checker["audit"](source)["matches"]


def test_prohibitions_and_consequences_survive_translation() -> None:
    for i, words in enumerate(
        (
            ("prohibits", "valves", "actuators", "driving"),
            ("proíbe", "válvulas", "atuadores", "dirigindo"),
        )
    ):
        tape, track = TEXT["G1-H04"][i], TEXT["G1-T04"][i]
        assert "PTFE" in tape and all(w in tape for w in words[:3])
        assert words[0] in track and words[-1] in track
