import pytest
from pathlib import Path
from pydantic import ValidationError
from diyilc.model import Project,Wire,Terminal,catalog,save,load
from diyilc.pickup_cables import create_pickup_cable,cable_warnings
from diyilc.electrical import analyze,element_connections
from diyilc.validation import pickup_topology,electrical_validation

def setup(key='production82.pickup.sh4_jb'):
    p=Project();defs=catalog();pickup=p.add(key,defs[key],0,0);pot=p.add('production82.potentiometer.bourns_pdb241_gtr02',defs['production82.potentiometer.bourns_pdb241_gtr02'],100,30)
    c=create_pickup_cable(p,pickup.id);return p,pickup,pot,c

@pytest.mark.parametrize('key,colors',[
 ('production82.pickup.sh4_jb',['#171717','#ffffff','#279b49','#df3030']),
 ('production82.pickup.x2n_dp102',['#df3030','#171717','#279b49','#ffffff'])])
def test_documented_manufacturer_mapping_independent_open_ends(key,colors,tmp_path):
    p,a,pot,c=setup(key);wires=[p.wires[k] for k in c.conductor_wire_ids]
    assert [w.color for w in wires]==colors
    assert [w.source.terminal_id for w in wires]==['coil_a_start','coil_a_finish','coil_b_start','coil_b_finish']
    assert len(c.conductors)==5 and p.wires[c.shield_wire_id].source==Terminal(component_id=a.id,terminal_id='shield')
    assert all(w.destination is None for w in p.wires.values()) and len(analyze(p).switch_contacts)==0
    assert not analyze(p).invalid_endpoints and not element_connections(p)[-1].kind=='direct'
    assert all(len(net)==1 for net in analyze(p).nets)
    save(p,tmp_path/'partial.diyilc');assert load(tmp_path/'partial.diyilc')==p

@pytest.mark.parametrize('key',['humbucker','pickup.generic.covered_screw_slug','production83.pickup.tv_classic_neck'])
def test_unresolved_mapping_never_auto_connects_or_infers_color(key):
    p,a,pot,c=setup(key)
    assert all(w.source is None and w.destination is None for w in p.wires.values())
    assert set(c.mapping_status.values())=={'unresolved'} and not c.pickup_terminal_map
    assert len(cable_warnings(p,c))==10
    wire=p.wires[c.conductor_wire_ids[0]];pin=next(iter(p.definitions[a.definition_id].terminals));p.reassign_endpoint(wire.id,'source',Terminal(component_id=a.id,terminal_id=pin));assert wire.source.terminal_id==pin

def test_free_ends_have_no_synthetic_terminal_or_accidental_net():
    with pytest.raises(ValidationError):Wire(source_free=(0,0,0))
    p,a,pot,c=setup();wire=p.wires[c.conductor_wire_ids[0]]
    wire.destination_free=p.endpoint(Terminal(component_id=pot.id,terminal_id='case_ground'))
    assert len(analyze(p).net_for((a.id,'coil_a_start')))==1
    assert not analyze(p).invalid_endpoints
    p.reassign_endpoint(wire.id,'destination',Terminal(component_id=pot.id,terminal_id='case_ground'))
    assert (pot.id,'case_ground') in analyze(p).net_for((a.id,'coil_a_start'))

@pytest.mark.parametrize('scheme,expected',[('series','series'),('parallel','parallel'),('split','coil_b_bypassed')])
def test_explicit_wiring_topologies_and_separate_shield(scheme,expected):
    p,a,pot,c=setup();pins={p.wires[k].source.terminal_id:p.wires[k] for k in c.conductors.values()};t=lambda pin:Terminal(component_id=pot.id,terminal_id=pin)
    targets={'coil_a_start':'lug_1','coil_a_finish':'lug_3','coil_b_start':'case_ground','coil_b_finish':'lug_3','shield':'case_ground'}
    if scheme=='parallel':targets.update(coil_a_finish='case_ground',coil_b_finish='lug_1')
    if scheme=='split':targets.update(coil_a_finish='case_ground',coil_b_finish='case_ground')
    original=p.definitions[a.definition_id].engineering.pickup.model_dump()
    for pin,target in targets.items():p.reassign_endpoint(pins[pin].id,'destination',t(target))
    assert pickup_topology(p,a.id)['topology']==expected
    assert p.definitions[a.definition_id].engineering.pickup.model_dump()==original
    assert not any(e.kind=='pickup_coil' and 'shield' in (e.source[1],e.destination[1]) for e in element_connections(p))

def test_breakout_pickup_pot_movement_and_reassign_preserve_ids(tmp_path):
    p,a,pot,c=setup();wire=p.wires[c.conductor_wire_ids[0]];p.reassign_endpoint(wire.id,'destination',Terminal(component_id=pot.id,terminal_id='wiper'))
    identities=c.conductors.copy();before=analyze(p).nets;start=p.cable_path(c)[0];c.jacket_end=(40,50,10);wire.destination_breakout_controls=[(45,40,20),(60,40,10)];a.place(20,30,90);pot.place(120,30,180)
    assert p.cable_path(c)[0]!=start and c.conductors==identities and analyze(p).nets==before
    assert p.wire_path(wire)[-1]==p.endpoint(wire.destination)
    save(p,tmp_path/'move.diyilc');assert load(tmp_path/'move.diyilc')==p

def test_configuration_scoped_advisories_and_mapping_mismatch():
    p,a,pot,c=setup();assert all('short' not in warning or 'not a short' in warning for warning in cable_warnings(p,c))
    c.wiring_intent='series';assert any('Expected series' in warning for warning in cable_warnings(p,c))
    wire=p.wires[c.conductor_wire_ids[0]];p.reassign_endpoint(wire.id,'source',Terminal(component_id=a.id,terminal_id='coil_b_finish'))
    assert any('differs from documented' in warning for warning in cable_warnings(p,c))
    assert c.id in electrical_validation(p)['pickup_cable_warnings']

def test_unsupported_pickup_is_rejected_without_modification():
    p=Project();d=catalog()['strat'];a=p.add('strat',d,0,0);before=p.model_dump_json()
    with pytest.raises(ValueError):create_pickup_cable(p,a.id)
    assert p.model_dump_json()==before

@pytest.mark.parametrize('scheme,expected',[('series','series'),('split','coil_b_bypassed'),('parallel','parallel')])
def test_bundled_gui_created_demonstrations(scheme,expected):
    from diyilc.pickup_cables import load_demo
    p=load_demo(scheme);c=next(iter(p.cables.values()));assert c.wiring_intent==scheme
    assert pickup_topology(p,c.pickup_component_id)['topology']==expected
    assert not analyze(p).invalid_endpoints and len(c.conductors)==5

def test_dpdt_phase_reversal_routes_without_altering_magnetic_metadata():
    p,a,pot,c=setup();defs=catalog();d=defs['switch.generic.dpdt_on_on'];switch=p.add(d.definition_id,d,40,50)
    assert d.states==[[('a_common','a_1'),('b_common','b_1')],[('a_common','a_2'),('b_common','b_2')]]
    before=p.definitions[a.definition_id].engineering.pickup.model_dump()
    by={p.wires[k].source.terminal_id:p.wires[k] for k in c.conductors.values()};t=lambda owner,pin:Terminal(component_id=owner.id,terminal_id=pin)
    for pin,owner,target in [('coil_a_start',switch,'a_common'),('coil_b_start',switch,'b_common'),('coil_a_finish',pot,'lug_3'),('coil_b_finish',pot,'lug_3'),('shield',pot,'case_ground')]:p.reassign_endpoint(by[pin].id,'destination',t(owner,target))
    for pin,target in [('a_1','lug_1'),('a_2','case_ground'),('b_1','case_ground'),('b_2','lug_1')]:
        wire=Wire(source=t(switch,pin),destination=t(pot,target));p.wires[wire.id]=wire
    for position,expected in [(1,'lug_1'),(2,'case_ground')]:
        switch.properties['position']=position;assert (pot.id,expected) in analyze(p).net_for((a.id,'coil_a_start'))
        assert pickup_topology(p,a.id)['topology']=='series'
        assert (pot.id,'case_ground') in analyze(p).net_for((a.id,'shield'))
    assert p.definitions[a.definition_id].engineering.pickup.model_dump()==before
