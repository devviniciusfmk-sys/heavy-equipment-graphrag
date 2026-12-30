"""Independent contract checks. Written against the public contract by a separate reviewer."""
from pathlib import Path
import json, re
import pytest
from equip.answer import TemplateComposer, enforce, verify
from equip.answer.focus import focus
from equip.schemas import AskRequest, Citation, Evidence

ROOT = Path("tests/fixtures")
def sim(name="torque_5200"):
    return Evidence.model_validate_json((ROOT/"evidence"/(name+".json")).read_bytes())

def real(i):
    raw = json.loads((ROOT/"real"/f"real-{i:02d}.json").read_bytes())
    return Evidence.model_validate(raw["evidence"])

def ask(ev, text):
    q = AskRequest(machine=ev.machine, question=text)
    a = TemplateComposer().compose(q,ev)
    print(text, a.status, a.refusal, a.confidence, a.safety, a.text, [(c.section_id,c.quote) for c in a.citations],sep=" | ")
    return q,a

def errors(q,ev,a):
    return [v.code for v in verify(q,ev,a).violations]

@pytest.mark.parametrize("i,code", [(10,"PD-2702"),(22,"PX-7731-C")])
def test_part_keeps_required_warning(i,code):
    ev = real(i)
    q,a = ask(ev, f"Which part is {code}?")
    assert any(s.rel=="REQUIRES_SAFETY" for p in ev.paths for s in p.steps)
    print("full",errors(q,ev,a),"focused",errors(q,focus(q,ev).evidence,a))
    assert a.status=="refused" or "Procedure:" not in a.text or "Safety: hydraulic lockout." in a.safety

def test_chain_keeps_required_warning():
    ev = sim()
    q,a = ask(ev, "Follow the replacement chain for PX-7731-A. Which kit is current?")
    assert "PX-7731-A was superseded by PX-7731-B" in a.text and "PX-7731-B was superseded by PX-7731-C" in a.text
    assert "Current part: PX-7731-C" in a.text
    assert "safety_warning_missing" not in errors(q,ev,a)

def test_numeric_ids_ignore_free_name():
    ev = real(10)
    for i,f in enumerate([f for f in ev.facts if f.value in (410,455)],11):
        key = f.node_id
        f.node_id = f"spec:{i}"
        for p in ev.paths:
            if p.ends_at == key:
                p.ends_at = p.steps[-1].dst = f.node_id
    ctl = ev.model_copy(deep=True)
    ctl.facts[1].name = "Guard bolt"
    q = "What is the cutting edge bolt torque?"
    before, after = (ask(x,q)[1] for x in (ev,ctl))
    assert (before.status,before.refusal)==(after.status,after.refusal)

@pytest.mark.parametrize("i", [22, 32])
def test_real_value_source_and_label(i):
    ev = real(i)
    q,a = ask(ev, "What is the swing seal torque?" if i==22 else "What is the case bolt torque?")
    val = "210 N·m" if i==22 else "260 N·m"
    assert val in a.text and any(val in c.quote for c in a.citations)
    assert verify(q,ev,a).ok
    if i==22:
        assert any("5000" in c.quote and val in c.quote for c in a.citations)
    else:
        assert "PX-210 case bolts" in a.text

def test_late_serial():
    ev = Evidence.model_validate_json(Path(__file__).with_name("PD-8000.json").read_bytes())
    q,a = ask(ev, "What is the sprocket nut torque?")
    assert verify(q,ev,a).ok
    assert "585 N·m" in a.text and "560 N·m" not in a.text
    assert any("585 N·m" in c.quote and "8000" in c.quote for c in a.citations)

@pytest.mark.parametrize("subject,expected", [("swing housing","answered"),("swing housing draft","no_evidence"),("swing seal housing","answered"),("swing housing in the internal draft shop note","no_evidence")])
def test_threshold(subject,expected):
    ev = real(22)
    q,a = ask(ev, f"What is the {subject} torque?")
    if a.refusal == "needs_lockout_confirmation":
        a = TemplateComposer().compose(q.model_copy(update={"lockout_confirmed": True}), ev)
    assert (a.refusal or a.status)==expected, (subject, a.text)
    if expected == "no_evidence":
        assert "210" not in a.text and "245" not in a.text

def test_conflict_real():
    ev = real(10)
    q,a = ask(ev, "What is the cutting edge bolt torque?")
    assert a.refusal=="conflicting_sources" and a.confidence is None
    assert len(a.citations)==2
    for fact in [f for f in ev.facts if f.value in (410,455)]:
        assert any(c.section_id==fact.section_id and f"{fact.value:g} N·m" in c.quote for c in a.citations)

def test_no_uncited_conflict_value():
    ev = sim("conflict_5200")
    q,a = ask(ev,"Fault E42 on the swing motor, what is the bolt torque?")
    assert a.refusal=="conflicting_sources"
    assert all(any(val in c.quote for c in a.citations) for val in re.findall(r"\d+ N·m", a.text))

def test_no_missing_conflict_citation():
    ev = real(10)
    ev.sections[1].body = ""
    q,a = ask(ev,"What is the cutting edge bolt torque?")
    assert a.refusal=="failed_verification" or (a.refusal=="conflicting_sources" and len(a.citations)==2)

def test_no_fabricated_refusal_citation():
    ev = real(10)
    q,a = ask(ev,"What is the cutting edge bolt torque?")
    assert a.refusal=="conflicting_sources"
    changed = a.model_copy(update={"citations":[Citation(section_id="invented",quote="This source does not exist.")]})
    assert not verify(q,ev,changed).ok

@pytest.mark.parametrize("part",["PX-7731-A","px-7731-a"])
def test_chain_required_if_old_part_asked(part):
    ev = sim()
    q,a = ask(ev,f"Which kit replaces {part}?")
    assert "Current part: PX-7731-C" in a.text
    short = a.model_copy(update={"text":"Current part: PX-7731-C.", "safety":["Safety: lockout."]})
    print("full",errors(q,ev,short))
    assert "supersede_step_missing" in errors(q,ev,short)

@pytest.mark.parametrize("value",["5000 N·m","5000 N m","5000 NM","5000"])
def test_serial_cannot_become_torque(value):
    ev = sim()
    q,a = ask(ev,"Fault E42 on the swing motor, what is the bolt torque?")
    assert "245 N·m" in a.text and a.status=="answered"
    changed = a.model_copy(update={"text":a.text.replace("245 N·m",value)})
    print("changed",value,errors(q,ev,changed))
    assert enforce(q,ev,changed).refusal=="failed_verification"

def test_false_part_from_free_name():
    ev = sim()
    q,a = ask(ev,"Fault E42 on the swing motor, what is the bolt torque?")
    assert "PX-9999-X" not in ev.model_dump_json()
    ev.facts[0].name = "PX-9999-X"
    changed = a.model_copy(update={"text":a.text+"\nInstall PX-9999-X."})
    assert enforce(q,ev,changed).refusal=="failed_verification"
