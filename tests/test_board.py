"""Independent contact partition for a small unpowered amplifier exercise."""
from pathlib import Path
import pytest
from diyilc import board
from diyilc.assembly import plan
from diyilc.board_parts import DIP, mapping, options
from diyilc.board_route import Z, occupied, path, grid
from diyilc.electrical import analyze
from diyilc.model import Project, load, save
from diyilc.schematic_import import read_source


@pytest.fixture
def ir():
    return read_source(Path(board.__file__).parent / "assets/schematics/board_audio.xml")


def choices(ir):
    return {ref:options(c)[0] for ref,c in ir.components.items()}


def simulate_review(p):
    """Synthetic QA inputs only, never loaded automatically for any real project."""
    from diyilc.readiness import evidence,unit
    from diyilc.board import finish
    for ref in [*p.imported_schematic.ir.components,"@board","@wire"]:
        p.assembly.board.reviews[ref]=evidence(p,ref,"Simulated fixture review • no hardware tested",
            *([16.0,5.0] if unit(p,ref)=="V" else [2.0,1.0] if unit(p,ref) else []))
    return finish(p)


@pytest.fixture
def project(ir):
    return simulate_review(board.build(ir,choices(ir),reviewed=True))


def test_source_to_actual_physical_nets(project):
    expected = ["U1.1 C3.1", "U1.8 C3.2", "U1.7 C4.1",
                "U1.5 J3.1 R2.1", "C2.1 R2.2", "U1.3 R1.1 J1.1",
                "U1.6 J2.1 C1.1", "U1.4 U1.2 J1.2 J2.2 J3.2 C4.2 C1.2 C2.2 R1.2"]
    ids = project.imported_schematic.component_ids
    names = {(cid,str(i) if ref[0] in "UJ" else "ab"[i-1]):f"{ref}.{i}"
             for ref,cid in ids.items() for i in range(1,9 if ref=="U1" else 3)}
    assert {frozenset(names[t] for t in net) for net in analyze(project).nets} == {
        frozenset(group.split()) for group in expected}
    assert len(occupied(project))==26
    assert len(project.wires)==18
    assert len(project.assembly.board.checks)==4
    assert board.compare_source(project)["connectivity_match"]
    assert project.definition_for(project.components[ids["R1"]]).visual_asset_id
    assert board.bom(project)[-2][2]=="42 × 26"
    assert board.bom(project)[-1][3]=="18"
    for w in project.wires.values():
        points=project.wire_path(w)
        assert grid(points[0])[2]==grid(points[-1])[2]==0
        assert all(p[2] in Z[1:] for p in points[1:-1])


def test_package_evidence(ir):
    chip=ir.components["U1"]
    assert options(chip)[0]=="LM386N-1"
    assert DIP["1"]==(-1.5,1.5) and DIP["8"]==(1.5,1.5)
    assert mapping(chip,"LM386N-1")=={str(i):str(i) for i in range(1,9)}
    chip.value_text="LM386M-1"
    assert not options(chip)
    chip.value_text="LM386"
    assert options(chip)[0]=="dip"
    chip.pins["4"].function="output"
    with pytest.raises(ValueError,match="conflicts"):
        mapping(chip,"LM386N-1")


def test_polarity(ir):
    c=ir.components["C1"]
    c.kind="polarized_capacitor"
    with pytest.raises(ValueError):
        mapping(c,"electro")
    c.pins["1"].function="negative"
    c.pins["2"].function="positive"
    assert mapping(c,"electro")=={"1":"negative","2":"positive"}
    project=board.build(ir,choices(ir),reviewed=True)
    assert any("polarity" in s for s in project.assembly.warnings)
    assert not project.assembly.instructions
    with pytest.raises(ValueError):
        plan(project)


@pytest.mark.parametrize("fault",["tilt","edge","overlap","off_grid","missing","short","oversize","bend","map"])
def test_reject_damaged_layout(project,fault):
    link=project.imported_schematic
    part=project.components[link.component_ids["U1"]]
    x,y,z=part.position
    wire=next(iter(project.wires.values()))
    if fault=="tilt":part.orientation=(0,0,45)
    if fault=="edge":part.position=(0,y,z)
    if fault=="overlap":part.position=project.components[link.component_ids["R1"]].position
    if fault=="off_grid":part.position=(x+.01,y,z)
    if fault=="missing":project.wires.pop(wire.id)
    if fault=="short":wire.destination=next(w.source for w in project.wires.values() if w.label!=wire.label)
    if fault=="oversize":wire.insulation_mm=1.4
    if fault=="bend":wire.controls[0]=(x,y,-1)
    if fault=="map":link.pin_maps["U1"]["1"]="2"
    with pytest.raises(ValueError):
        board.validate(project)
    with pytest.raises(ValueError):
        plan(project)


def test_crossing_exclusion(project):
    # An occupied lane across the entire board forces an insulated depth change.
    b=project.assembly.board
    wall={(5,y,1) for y in range(b.rows)}
    route=path((2,5,1),(9,5,1),b,wall,{(2,5),(9,5)},board.noop)
    assert not wall.intersection(route) and (5,5,2) in route
    with pytest.raises(ValueError):
        path((2,5,1),(9,5,1),b,wall,{(5,y) for y in range(b.rows)},board.noop)


def test_infeasible_or_cancelled(ir):
    before=ir.model_dump()
    with pytest.raises(ValueError):
        board.build(ir,choices(ir),12,10)
    def cancel(*args):
        raise InterruptedError
    with pytest.raises(InterruptedError):
        board.build(ir,choices(ir),progress=cancel)
    assert ir.model_dump()==before


def test_guide_persistence(project,tmp_path):
    steps=plan(project)
    assert len(steps)==30
    assert {s.owner for s in steps if s.owner}==set(project.wires)|set(project.components)
    assert all("below" in s.text for s in steps if s.owner in project.wires)
    project.assembly.completed=[steps[0].key]
    dest=tmp_path/"saved.diyilc"
    save(project,dest)
    reopened=load(dest)
    assert reopened.assembly.completed==[steps[0].key]
    assert plan(reopened)==steps
    assert reopened.imported_schematic==project.imported_schematic
    assert Project.model_validate({"format_version":8}).assembly is None


def test_refit_is_a_preview(project):
    current=project.assembly.board.packages
    candidate=board.refit(project,{**current,"C1":"ceramic"},42,26,False)
    assert current["C1"]=="film"
    assert candidate.wires==project.wires
    assert not candidate.assembly.instructions
    assert not board.compare_source(candidate)["physical_packages_resolved"]
    edited=board.reroute(project)
    assert set(edited.wires)==set(project.wires)
    assert not edited.assembly.instructions
    assert plan(project)
