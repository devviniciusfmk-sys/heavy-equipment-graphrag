from equip.answer import assess
from equip.answer.confidence import complete_path, text_confirmed

from .conftest import Loader, make_request


def test_high_needs_path_text_confirmation_and_verified_repair(load: Loader) -> None:
    level, reasons = assess(make_request(), load("torque_5200"))
    assert level == "high"
    assert len(reasons) >= 3


def test_medium_without_verified_repair(load: Loader) -> None:
    evidence = load("torque_5200")
    evidence.verified_repairs = {}
    level, reasons = assess(make_request(), evidence)
    assert level == "medium"
    assert any("No verified field repair" in r for r in reasons)


def test_zero_verified_repairs_does_not_count(load: Loader) -> None:
    evidence = load("torque_5200")
    evidence.verified_repairs = {"cause:worn-swing-seal": 0}
    assert assess(make_request(), evidence)[0] == "medium"


def test_verified_repair_for_a_cause_off_the_path_does_not_count(load: Loader) -> None:
    evidence = load("torque_5200")
    evidence.verified_repairs = {"cause:other": 3}
    assert assess(make_request(), evidence)[0] == "medium"


def test_verified_repair_on_a_non_cause_node_does_not_count(load: Loader) -> None:
    evidence = load("torque_5200")
    evidence.verified_repairs = {"procedure:replace-swing-seal": 3}
    assert assess(make_request(), evidence)[0] == "medium"


def test_medium_when_a_stated_section_was_graph_only(load: Loader) -> None:
    evidence = load("torque_5200")
    for s in evidence.sections:
        if s.section_id.endswith("#swing-bolts"):
            s.found_by = ["graph"]
    assert not text_confirmed(evidence)
    level, reasons = assess(make_request(), evidence)
    assert level == "medium"
    assert any("text search" in r for r in reasons)


def test_truncated_caps_at_medium(load: Loader) -> None:
    assert assess(make_request(), load("truncated_5200"))[0] == "medium"


def test_low_for_text_only_with_reason(load: Loader) -> None:
    level, reasons = assess(make_request(), load("text_only"))
    assert level == "low" and "Text search only" in reasons[0]


def test_low_for_incomplete_path(load: Loader) -> None:
    evidence = load("torque_5200")
    evidence.paths = [p for p in evidence.paths if p.ends_at.startswith("tool:")]
    # tool step alone still has FIXED_BY, so cut it down to the INDICATES step only
    evidence.paths[0].steps = evidence.paths[0].steps[:1]
    evidence.paths[0].ends_at = evidence.paths[0].steps[0].dst
    assert not complete_path(evidence)
    assert assess(make_request(), evidence)[0] == "low"


def test_broken_path_is_not_complete(load: Loader) -> None:
    evidence = load("torque_5200")
    evidence.paths[1].steps[1].src = "cause:somewhere-else"
    evidence.paths = [evidence.paths[1]]
    assert not complete_path(evidence)
