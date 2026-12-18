"""Phase 4 contracts: frozen references, explicit matrices, mechanical independence."""
from pathlib import Path
import json
import pytest
from pydantic import ValidationError
from diyilc.model import Project, Terminal, Wire, catalog, load, save
from diyilc.electrical import analyze
from diyilc.phase4 import (POT_ID, electrical_lookup, package_lookup, pot_package,
                          make_phase4_demo)


def test_layer_lookup_and_immutable_instance_ids():
    definitions = catalog()
    definition = definitions[POT_ID]
    assert definition.definition_id == POT_ID
    assert definition.type_id == 'potentiometer'
    assert package_lookup('package.pot.round.16mm').dimensions[0] == 16
    assert electrical_lookup('electrical.pot.1m.linear').values['resistance_ohms'] == 1e6
    project = Project()
    a = project.add(POT_ID, definition, 0, 0)
    b = project.add(POT_ID, definition, 20, 0)
    assert a.id != b.id
    with pytest.raises(ValidationError):
        a.id = b.id
    a.place(5, 7, 90)
    assert a.instance_id == a.id


@pytest.mark.parametrize('diameter', [16,24,25,28,21.5])
def test_resize_preserves_wires_values_and_other_instances(tmp_path, diameter):
    project = Project()
    definition = catalog()[POT_ID]
    a = project.add(POT_ID, definition, 30, 40)
    b = project.add(POT_ID, definition, 90, 40)
    source = Terminal(component_id=a.id, terminal_id='wiper')
    wire = Wire(source=source, destination=Terminal(component_id=b.id, terminal_id='case_ground'),
                controls=[(50,80,10)])
    project.wires[wire.id] = wire
    before = a.properties.copy()
    a.place(30,40,90)
    project.set_package(a.id,pot_package(diameter,shaft_type='solid',shaft_length_mm=19))
    assert a.properties == before
    assert project.definition_for(a).dimensions[:2] == (diameter,diameter)
    assert project.definition_for(b).dimensions[:2] == (24,24)
    assert project.endpoint(source) == pytest.approx((30-(diameter/2+3),40,2))
    assert project.wire_path(wire)[0] == project.endpoint(source)
    assert wire.controls == [(50,80,10)]
    a.properties['resistance_ohms'] = 25000
    a.properties['taper'] = 'reverse_audio'
    assert project.definition_for(a).dimensions[0] == diameter
    save(project,tmp_path/'resized.diyilc')
    assert load(tmp_path/'resized.diyilc') == project
    assert analyze(project).net_for((a.id,'lug_1')) == ((a.id,'lug_1'),)


@pytest.mark.parametrize('key,count,detents,contacts',[
 ('switch.blade.3way.conventional',8,3,[2,2,2]),
 ('switch.blade.4way.tele',10,4,[2,2,2,2]),
 ('switch.blade.5way.strat',8,5,[2,4,2,4,2]),
 ('switch.blade.5way.fender_super_0992251000',24,5,[4]*5),
 ('switch.blade.5way.oak_grigsby_super',24,5,[4]*5),
])
def test_switch_detents_pole_isolation_rotation_and_roundtrip(tmp_path,key,count,detents,contacts):
    definition = catalog()[key]
    assert len(definition.terminals) == count
    assert len(set(definition.terminals.values())) == count
    assert len(definition.states) == detents
    assert set(definition.terminal_labels) == set(definition.terminals)
    project = Project()
    part = project.add(key,definition,0,0)
    for index,state in enumerate(definition.states):
        part.properties['position'] = index+1
        assert len(state) == contacts[index]
        expected = [(tuple((part.id,a)),tuple((part.id,b))) for a,b in state]
        assert analyze(project).switch_contacts == expected
        for a,b in state:
            assert a.split('_')[1] == b.split('_')[1]
        part.place(30,40,90)
        assert analyze(project).switch_contacts == expected
        for net in analyze(project).nets:
            assert len({pin[1].split('_')[1] for pin in net}) == 1
    save(project,tmp_path/'switch.diyilc')
    assert load(tmp_path/'switch.diyilc') == project


def test_documented_lug_order_and_evidence_limits():
    definitions = catalog()
    conventional = definitions['switch.blade.3way.conventional']
    upper = sorted(((point[0],t) for t,point in conventional.terminals.items() if point[1]<0))
    assert [t for _,t in upper] == ['pole_a_throw_1','pole_a_throw_2','pole_a_throw_3','pole_a_common']
    super_switch = definitions['switch.blade.5way.oak_grigsby_super']
    upper = sorted(((point[0],t) for t,point in super_switch.terminals.items() if point[1]<0))
    assert [t for _,t in upper][:6] == ['pole_a_common']+[f'pole_a_throw_{i}' for i in (5,4,3,2,1)]
    assert super_switch.electrical_specification.verification == 'verified'
    assert super_switch.physical_package.verification == 'provisional'
    assert definitions['switch.blade.4way.tele'].electrical_specification.verification == 'unverified'
    assert definitions['switch.blade.5way.fender_super_0992251000'].documentation


@pytest.mark.parametrize('path',list(map(Path,Path(__file__).with_name('shipped_examples.txt').read_text().splitlines())))
def test_actual_legacy_projects_migrate_without_reference_changes(tmp_path,path):
    original = json.loads(path.read_text(encoding='utf-8'))
    project = load(path)
    assert project.format_version == 8
    for key,part in original['components'].items():
        actual = project.components[key]
        assert actual.id == part['id']
        assert actual.definition_id == part['definition_id']
        assert list(actual.position) == part['position']
        assert list(actual.orientation) == part['orientation']
        assert actual.properties == part['properties']
    for key,wire in original['wires'].items():
        assert project.wires[key].source.model_dump() == wire['source']
        assert project.wires[key].destination.model_dump() == wire['destination']
        assert [list(point) for point in project.wires[key].controls] == wire['controls']
    before = analyze(project)
    save(project,tmp_path/path.name)
    restored = load(tmp_path/path.name)
    assert analyze(restored) == before
    for key,definition in original['definitions'].items():
        assert restored.definitions[key].terminals == {t:tuple(p) for t,p in definition['terminals'].items()}
        assert restored.definitions[key].states == [[tuple(pair) for pair in row] for row in definition.get('states',[])]


def test_reject_incompatible_package_and_future_schema():
    project = make_phase4_demo()
    part = next(iter(project.components.values()))
    with pytest.raises(ValueError,match='preserve'):
        project.set_package(part.id,pot_package(16))
    data=project.model_dump(); data['format_version']=99
    with pytest.raises(ValidationError):
        Project.model_validate(data)

def test_resize_after_sorted_json_reload_keeps_roles(tmp_path):
    project=make_phase4_demo()
    save(project,tmp_path/'sorted.diyilc')
    restored=load(tmp_path/'sorted.diyilc')
    part=next(p for p in restored.components.values() if p.definition_id==POT_ID)
    definition=restored.definition_for(part)
    restored.set_package(part.id,pot_package(16,terminal_ids=tuple(definition.terminals)))
    assert restored.definition_for(part).terminals['wiper'] == (0,11,2)
    assert restored.definition_for(part).terminals['case_ground'] == (0,-5.6,10)
