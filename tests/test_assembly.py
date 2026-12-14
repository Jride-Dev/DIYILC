from pathlib import Path
from importlib.resources import files
from itertools import pairwise
import pytest
from diyilc.assembly import create, plan, regenerate, PITCH, hole, route, eligibility
from diyilc.electrical import analyze
from diyilc.model import catalog, load, save, Project
from diyilc.schematic_layout import compare_source
from diyilc.schematic_import import read_source


@pytest.fixture(scope='module')
def library():
    return catalog()


@pytest.fixture
def source():
    return read_source(Path(str(files('diyilc')/'assets/schematics/audio-pad.xml')))


@pytest.mark.parametrize('span', [6,8])
def test_audio_pad(source, library, span, tmp_path):
    p = create(source, library, span)
    # Independent pi network specification. Two shunts around one series element.
    refs = {c.id:c.name for c in p.components.values()}
    assert {c.name:c.properties['resistance_ohms'] for c in p.components.values()} == {
        'R1':10000, 'R2':4700, 'R3':10000}
    nets = {frozenset(refs[c]+pin for c,pin in net) for net in analyze(p).nets}
    assert nets == {frozenset(pair) for pair in [('R1a','R2a'),('R2b','R3a'),('R1b','R3b')]}
    assert compare_source(p)['connectivity_match']
    assert len(plan(p)) == 10
    used = set()
    for wire in p.wires.values():
        path = p.wire_path(wire)
        assert path[0][2] == path[-1][2] == -2
        assert all(pt[2] == -3.5 for pt in path[1:-1])
        cells = set()
        for a,b in pairwise(path[1:-1]):
            ax,ay,bx,by = [round(v/2.54) for v in (*a[:2],*b[:2])]
            assert (ax == bx) != (ay == by)
            for x in range(min(ax,bx),max(ax,bx)+1):
                for y in range(min(ay,by),max(ay,by)+1):
                    assert 0 <= x < 11 and 0 <= y < 11
                    cells.add((x,y))
        assert not used.intersection(cells)
        used.update(cells)
    p.assembly.completed.append(plan(p)[1].key)
    path = tmp_path/'pad.diyilc'
    save(p,path)
    reopened = load(path)
    assert reopened == p and plan(reopened) == plan(p)


@pytest.mark.parametrize('fault', ['image','polar','mains','unknown','issues','nc','footprint','missing'])
def test_blocked(source, library, fault):
    c = source.components['R1']
    if fault == 'image': source.source.recognition = 'manual_assisted'
    if fault == 'polar': c.kind = 'polarized_capacitor'
    if fault == 'mains': source.nets[0].name = 'HT'
    if fault == 'unknown': c.normalized_value = None
    if fault == 'issues': source.issues.append('crossing')
    if fault == 'nc': c.pins['1'].no_connect = True
    if fault == 'footprint': c.properties['footprint'] = 'SMD'
    if fault == 'missing': source.nets.pop()
    with pytest.raises(ValueError):
        create(source,library,6)


@pytest.mark.parametrize('fault',['rotate','move','overlap','disconnect','reroute','mapping','gauge'])
def test_expert_invalidates(source,library,fault):
    p = create(source,library,6)
    part,other,_ = p.components.values()
    wire = next(iter(p.wires.values()))
    if fault == 'rotate': part.orientation = (0,0,45)
    if fault == 'move': part.position = (1,1,0)
    if fault == 'overlap': part.position = other.position
    if fault == 'disconnect': p.wires.pop(wire.id)
    if fault == 'reroute': wire.controls.clear()
    if fault == 'mapping': p.imported_schematic.pin_maps['R1']['1'] = 'b'
    if fault == 'gauge': wire.insulation_mm = 3
    with pytest.raises(ValueError):
        plan(p)


def test_isolation_and_regeneration(source,library):
    p = create(source,library,6)
    p.assembly.completed = [s.key for s in plan(p)]
    c = next(iter(p.components.values()))
    c.place(5*PITCH, PITCH, 0)
    with pytest.raises(ValueError): plan(p)
    preview = regenerate(p)
    assert preview.components == p.components
    assert list(preview.wires) == list(p.wires)
    assert plan(preview)[1].key not in preview.assembly.completed
    assert plan(preview)[2].key in preview.assembly.completed
    assert len(p.assembly.completed) == 10
    with pytest.raises(ValueError):
        route((0,0),(3,3),{(1,0),(0,1)})
    assert Project.model_validate({'format_version':7}).assembly is None


def test_ordinary_file_has_no_assembly_extension(tmp_path):
    path = tmp_path/'ordinary.diyilc'
    save(Project(),path)
    assert '"assembly"' not in path.read_text(encoding='utf-8')


def test_unsupported_rating_and_orientation(source,library):
    p = create(source,library,6)
    p.imported_schematic.warnings.append('High-voltage circuit')
    with pytest.raises(ValueError):
        plan(p)
    source.components['R1'].pins['2'].electrical_type = 'power_in'
    with pytest.raises(ValueError):
        create(source,library,6)


def test_alternate_two_resistor_network(source,library):
    del source.components['R3']
    source.nets.pop()
    source.nets[1].pins[1].reference = 'R1'
    source.nets[1].pins[1].pin = '2'
    source.original_snapshot['nets'] = [n.model_dump(mode='json') for n in source.nets]
    p = create(source,library,8)
    assert len(plan(p)) == 7 and len(p.wires) == 2
    assert len(analyze(p).nets) == 2
