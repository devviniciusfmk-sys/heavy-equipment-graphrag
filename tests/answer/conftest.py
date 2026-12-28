from collections.abc import Callable
from pathlib import Path

import pytest

from equip.schemas import Answer, AskRequest, Evidence, Machine

Loader = Callable[[str], Evidence]
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "evidence"


@pytest.fixture
def load() -> Loader:
    def _load(name: str) -> Evidence:
        return Evidence.model_validate_json((FIXTURES / f"{name}.json").read_text())

    return _load


def make_request(
    serial: int | None = 5200,
    model: str | None = "PX-210",
    question: str = "Fault E42 on the swing motor, what is the bolt torque?",
) -> AskRequest:
    return AskRequest(question=question, machine=Machine(model=model, serial=serial))


@pytest.fixture
def request5200() -> AskRequest:
    return make_request()


@pytest.fixture
def good_answer(load: Callable[[str], Evidence], request5200: AskRequest) -> Answer:
    from equip.answer import TemplateComposer

    answer = TemplateComposer().compose(request5200, load("torque_5200"))
    assert answer.status == "answered", answer.text
    return answer
