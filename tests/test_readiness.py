"""Construction evidence must survive independently of physical connectivity."""
import json
from pathlib import Path

import pytest
from diyilc import board, readiness as rd
from diyilc.model import load,save
from diyilc.schematic_values import extract_value,potentiometer
from diyilc.schematic_import import read_source,source_reference
from diyilc.visual_review import VisualCandidate,VisualSession,reconstruct

SAMPLE=Path(board.__file__).parent/"assets/schematics/board_audio.xml"


@pytest.mark.parametrize("mark,value,letter",[
    ("10KA",10000,"A"),("A10K",10000,"A"),("B10K",10000,"B"),("10KB",10000,"B"),
    ("B100K",100000,"B"),("A500K",500000,"A"),("1MA",1000000,"A"),
    ("250KA",250000,"A"),("500KB",500000,"B"),("4K7A",4700,"A")])
def test_taper_is_not_a_curve(mark,value,letter):
    assert potentiometer(mark)==(value,letter)
    assert extract_value(mark,"potentiometer")== (value,"Ω")
    assert extract_value(mark,"resistor")[0] is None


@pytest.fixture
def p():
    ir=read_source(SAMPLE)
    return board.build(ir,{r:board.options(c)[0] for r,c in ir.components.items()},reviewed=True)


def test_checkbox_cannot_supply_missing_ratings(p):
    issues=rd.inspect(p)
    assert all(any(x.item==ref and x.severity==rd.REVIEW for x in issues)
               for ref in ["U1","R1","C1","J1","@board","@wire"])
    assert any("4–12 V" in x.message for x in issues)
    assert not p.assembly.instructions
    with pytest.raises(ValueError):board.guide(p)
    for rating,stress in ((None,None),(2,3),(0,0),(16,1),(float("inf"),5)):
        with pytest.raises(ValueError):rd.evidence(p,"C1","test",rating,stress)
    with pytest.raises(ValueError):rd.evidence(p,"R1","",1,.1)
    rd.record(p,"C1",rd.evidence(p,"C1","test",16,5))
    assert rd.valid_review(p,"C1")
    d=p.definitions[p.components[p.imported_schematic.component_ids["C1"]].definition_id]
    d.dimensions=(0.5,0.5,0.5)
    assert not rd.valid_review(p,"C1")
    assert rd.inspect(p)[-1].status=="Blocked"


def test_reference_is_explicit_and_compares_contacts(p,tmp_path):
    assert rd.reference_result(p)==(None,[])
    with pytest.raises(ValueError):rd.read_reference(p,SAMPLE)
    expected=SAMPLE.with_suffix(".expected.json")
    rd.record(p,"@reference",rd.read_reference(p,expected))
    assert rd.reference_result(p)==(True,[])
    groups=json.loads(expected.read_text())["nets"]
    groups[0][1],groups[-1][0]=groups[-1][0],groups[0][1]
    other=tmp_path/"other.json"
    other.write_text(json.dumps({"nets":groups}))
    rd.record(p,"@reference",rd.read_reference(p,other))
    assert rd.reference_result(p)[0] is False
    assert board.compare_source(p)["connectivity_match"]
    assert not p.assembly.instructions
    dest=tmp_path/"edited.diyilc"
    save(p,dest)
    assert load(dest).assembly.board.reference==p.assembly.board.reference


def visual():
    source=source_reference("sample.png",b"sample","png","manual_assisted")
    session=VisualSession(provisional=True)
    gain=VisualCandidate(category="component",reference="Gain",kind="potentiometer",value="10KA",
        pins={"end_a":(1,1),"wiper":(1,2),"end_b":(1,3)},
        functions={"end_a":"passive","wiper":"wiper","end_b":"passive"})
    cap=VisualCandidate(category="component",reference="C1",kind="capacitor",value="10nF",
        pins={"1":(5,1),"2":(5,3)},functions={"1":"passive","2":"passive"})
    for c in (gain,cap):
        session.candidates[c.id]=c
        session.confirm(c.id)
    for a,b in (("end_a","1"),("end_b","2")):
        line=VisualCandidate(category="path",endpoints=[(gain.id,a),(cap.id,b)],points=[gain.pins[a],cap.pins[b]])
        session.candidates[line.id]=line
        session.confirm(line.id)
    crossing=VisualCandidate(category="junction",state="UNRESOLVED",points=[(4,2)])
    session.candidates[crossing.id]=crossing
    ir=reconstruct(source,session)
    return board.build(ir,{"Gain":"control","C1":"ceramic"}),crossing.id


def test_visual_reconciliation_and_legacy_pot(tmp_path):
    project,key=visual()
    ir=project.imported_schematic.ir
    assert ir.components["Gain"].properties["taper_mark"]=="A"
    assert any("taper provisional" in x.message for x in rd.inspect(project))
    ir.components["Gain"].normalized_value=None
    ir.issues.append("Gain: value not normalized: 10KA")
    project.components[project.imported_schematic.component_ids["Gain"]].properties.pop("resistance_ohms")
    project.assembly.board.fingerprint=board.fingerprint(project)
    dest=tmp_path/"old.diyilc"
    save(project,dest)
    restored=load(dest)
    after=restored.imported_schematic.ir
    assert after.components["Gain"].normalized_value==10000
    assert after.components["Gain"].value_text=="10KA"
    assert len(rd.pending(after.visual_review))==1
    assert not any("not normalized" in s for s in after.issues)
    assert restored.assembly.board.audit and restored.wires==project.wires
    trial=after.visual_review.model_copy(deep=True)
    trial.candidates[key].state="REJECTED"
    rd.apply_source(restored,trial)
    assert not rd.pending(after.visual_review)
    assert not after.visual_review.provisional
    assert not any(s.startswith(rd.PREFIX) for s in after.issues)
    assert restored.wires==project.wires and not restored.assembly.instructions
    trial=after.visual_review.model_copy(deep=True)
    next(c for c in trial.candidates.values() if c.category=="path").state="REJECTED"
    with pytest.raises(ValueError):rd.apply_source(restored,trial)
    assert restored.wires==project.wires


def test_wire_and_placement_failures_are_located(p):
    w=next(iter(p.wires.values()))
    w.insulation_mm=1.5
    assert any(x.owner==w.id and x.severity==rd.BLOCK for x in rd.inspect(p))
    part=next(iter(p.components.values()))
    part.position=(0,0,0)
    assert any(x.owner==part.id and x.section==rd.BOARD for x in rd.inspect(p))


def test_solder_face_and_progress(p,tmp_path):
    for ref in [*p.imported_schematic.ir.components,"@board","@wire"]:
        u=rd.unit(p,ref)
        entry=rd.evidence(p,ref,"simulated",*([16,5] if u=="V" else [1,.1] if u else []))
        rd.record(p,ref,entry)
    steps=board.guide(p)
    for s in steps:
        if s.owner in p.wires:
            assert s.underside and "A1 at lower right" in s.text
            w=p.wires[s.owner]
            for end in (w.source,w.destination):
                assert board.address(board.grid(p.endpoint(end))[:2]) in s.text
    step=steps[1]
    p.assembly.board.completed_evidence[step.key]=board.step_evidence(p,step)
    board.finish(p)
    assert p.assembly.completed==[step.key]
    path=tmp_path/"guide.diyilc"
    save(p,path)
    assert board.guide(load(path))==steps
    changed=board.refit(p,{**p.assembly.board.packages,"C1":"ceramic"},42,26,True)
    assert not changed.assembly.instructions and rd.valid_review(changed,"U1")
    assert not rd.valid_review(changed,"C1")
