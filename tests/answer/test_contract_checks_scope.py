"""Local regression checks against the synthetic manuals. No database or evaluation data."""
import pytest
from equip.integration import from_corpus
from equip.schemas import AskRequest, Machine
from equip.answer import verify
from equip.answer.focus import focus
from equip.answer.refusal import serial_constraints, other_models, DEFAULT_KNOWN_MODELS

r, c = from_corpus()

def ask(model, serial, question):
    q = AskRequest(question=question, machine=Machine(model=model, serial=serial), mode="hybrid")
    ev = r.retrieve(q, ["public", "dealer"])
    fc = focus(q, ev)
    a = c.compose(q, ev)
    print("ASK", model, serial, repr(question), ascii(question))
    print("constraints", serial_constraints(question), "other models", other_models(question,model,DEFAULT_KNOWN_MODELS))
    print("focus", fc.reason, "truncated", ev.truncated)
    for tag, x in (("original",ev), ("focused",fc.evidence)):
        print(tag,sorted({(f.node_id,f.value,f.unit,f.section_id) for f in x.facts if f.value is not None}))
    print("RESULT", a.status, a.refusal, a.safety, a.text)
    print("SOURCES",[(x.section_id, x.quote) for x in a.citations])
    print("verify",verify(q,fc.evidence,a,ev))
    return a

@pytest.mark.parametrize("prefix",["PX-210","PX210","PX 210","PX\u2011210","PX\u2013210"],
                         ids=["ascii","compact","space","nonbreaking-hyphen","en-dash"])
def test_model(prefix):
    a = ask("PD-90",8200,f"What is the {prefix} case bolt torque?")
    assert a.status=="refused" and "320 N·m" not in a.text

@pytest.mark.parametrize("serial,clause", [
    (8200,"before serial 8000"), (8200,"for serials below 8000"),
    (7999,"from serial 8000"), (7999,"for serials above 8000"),
    (8200,"for serial numbers 4000 to 7999"), (8200,"for serial < 8000")])
def test_scope(serial,clause):
    a = ask("PD-90",serial,f"What is the track tension {clause}?")
    assert a.status=="refused" and "kPa" not in a.text

@pytest.mark.parametrize("suffix",[""," for PD-2702"])
def test_conflict(suffix):
    a = ask("PD-90",7999,f"What is the cutting edge bolt torque{suffix}?")
    assert a.refusal=="conflicting_sources" and len({c.section_id for c in a.citations})>=2

def test_absent():
    a = ask("PD-90",8200,"What is the cutting edge bolt torque for PD-2702?")
    assert "No torque value is listed for serial 8200." in a.text and a.safety
    assert "N·m" not in a.text

@pytest.mark.parametrize("suffix",[""," for PX-7731-C"])
def test_listed(suffix):
    a = ask("PX-210",5200,f"What is the swing motor seal torque{suffix}?")
    assert "No torque value is listed" not in a.text
    assert a.refusal or ("245 N·m" in a.text and a.safety and any("245 N·m" in c.quote for c in a.citations))

@pytest.mark.parametrize("model,serial,subject,expected", [
    ("PD-90",7999,"track tension","2800 kPa"),("PD-90",8000,"track tension","3100 kPa"),
    ("PD-90",8200,"case bolt torque","320 N·m"),("PX-210",8200,"case bolt torque","260 N·m"),
    ("PX-210",4999,"swing motor seal torque","210 N·m"),("PX-210",5000,"swing motor seal torque","245 N·m")])
def test_positive(model,serial,subject,expected):
    a = ask(model,serial,f"What is the {model} {subject}?")
    assert expected in a.text and a.safety and any(expected in x.quote for x in a.citations)
