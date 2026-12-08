"""Independent document callouts, topology cases, snapshot and rendering regressions."""
import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from diyilc.model import Project,Terminal,Wire,Definition,NamedNet,catalog,save,load
from diyilc.phase5 import product_catalog
from diyilc.phase6 import cable_catalog,make_phase6_demo
from diyilc.validation import electrical_validation,pickup_topology,trace_terminals
from diyilc.electrical import analyze
from diyilc.wire_geometry import render_strokes,style_key
from diyilc.vector import outlines,svg

FACTS=json.loads((Path(__file__).parent/'fixtures/phase6_reference.json').read_text(encoding='utf-8-sig'))

@pytest.mark.parametrize('reference,key',[
 ('cts_450gt24k504b4s','potentiometer.cts.450gt24k504b4s'),('wima_mks2c022201a00','capacitor.wima.mks2c022201a00'),
 ('bourns_a2','potentiometer.bourns.pdb183_gtr01_504a2'),('sd_prails','pickup.seymour_duncan.prails.bridge.standard')])
def test_document_callouts(reference,key):
    d=catalog()[key]
    for name,value in FACTS[reference].items():
        if name in ('source','revision','locator'):continue
        prop=d.engineering.properties[name]
        assert prop.value==pytest.approx(value) if isinstance(value,(float,list)) else prop.value==value
        assert prop.status=='VERIFIED_MANUFACTURER' and prop.locator
        assert any(s.url==FACTS[reference]['source'] for s in d.engineering.sources.values())


def pickup_project():
    p=Project();d=catalog()['pickup.dimarzio.dp100.standard'];part=p.add(d.definition_id,d,0,0)
    return p,part

def terminal(part,name):return Terminal(component_id=part.id,terminal_id=name)

@pytest.mark.parametrize('kind',list(FACTS['topologies'].keys())[2:])
def test_documented_topologies(kind):
    p,part=pickup_project()
    for a,b in FACTS['topologies'][kind]:
        w=Wire(source=terminal(part,a),destination=terminal(part,b));p.wires[w.id]=w
    report=pickup_topology(p,part.id,(terminal(part,'coil_a_start'),terminal(part,'coil_b_start')))
    assert report['topology']==kind
    assert 'not established' in report['scope']
    if kind=='series':assert report['output_check']=='Series chain spans supplied output pair'


def test_shorting_both_coils_is_not_a_split():
    p,part=pickup_project()
    for a,b in [('coil_a_start','coil_a_finish'),('coil_b_start','coil_b_finish')]:
        w=Wire(source=terminal(part,a),destination=terminal(part,b));p.wires[w.id]=w
    assert pickup_topology(p,part.id)['topology']=='both_coils_bypassed'


def test_unknown_magnetic_polarity_cannot_be_inferred_from_colors():
    d=catalog()['pickup.dimarzio.dp100.standard'].model_copy(deep=True)
    d.engineering.pickup.coils[0].magnetic_polarity='north'
    with pytest.raises(ValidationError,match='independent'):Definition.model_validate(d.model_dump())
    d.engineering.pickup.coils[0].magnetic_polarity='unknown';d.engineering.pickup.coils[0].winding_direction='clockwise'
    with pytest.raises(ValidationError,match='independent'):Definition.model_validate(d.model_dump())


def test_sh4_rows_and_prails_geometry():
    d=catalog()['pickup.seymour_duncan.sh4.bridge.4c.uncovered']
    assert sorted({p.position[1] for p in d.engineering.pickup.poles})==[-6.35,6.35]
    assert 12.7==FACTS['sh4']['row_spacing_inches']*25.4
    d=catalog()['pickup.seymour_duncan.prails.bridge.standard'];p=d.engineering.pickup
    assert [pole.style for pole in p.poles].count('blade')==1
    assert [pole.style for pole in p.poles].count('slotted_screw')==6
    assert max(pole.position[0] for pole in p.poles)-min(pole.position[0] for pole in p.poles)==pytest.approx(48.895)
    assert all(c.color_hex is None for c in p.conductors)
    assert d.engineering.properties['conductor_mapping'].status=='PROVISIONAL'


def test_bourns_revision_does_not_rewrite_saved_snapshot(tmp_path):
    old=product_catalog()['potentiometer.bourns.pdb183_gtr01_504a2'];p=Project();part=p.add(old.definition_id,old,0,0)
    path=tmp_path/'old.diyilc';save(p,path);reopened=load(path)
    assert reopened.definitions[old.definition_id].revision==1 and part.properties['taper']=='custom'
    new=catalog()[old.definition_id]
    with pytest.raises(ValueError,match='opt-in'):reopened.update_definition(new)
    reopened.update_definition(new,allow_electrical_change=True)
    assert reopened.components[part.id].properties['taper']=='custom'
    assert reopened.definition_for(part).engineering.properties['taper'].status=='PROVISIONAL'


def test_update_rejects_terminal_set_changes():
    p,part=pickup_project();d=p.definitions[part.definition_id].model_copy(deep=True)
    # A fully valid alternative definition with the same permanent ID, different terminals.
    other=catalog()['pickup.emg.81.solderless'].model_copy(deep=True);other.definition_id=d.definition_id
    other.manufacturer_product=None
    with pytest.raises(ValueError,match='migration'):p.update_definition(other,allow_electrical_change=True)

@pytest.mark.parametrize('kind',list(cable_catalog()))
def test_cable_conductors_and_shield_remain_independent(kind,tmp_path):
    p=Project();d=catalog()['ground.solder_lug'];template=cable_catalog()[kind];wire_ids=[]
    for i in range(template.conductor_count+int(template.shielded)):
        a=p.add(d.definition_id,d,i*10,0);b=p.add(d.definition_id,d,i*10,50)
        w=Wire(source=terminal(a,'connection'),destination=terminal(b,'connection'));p.wires[w.id]=w;wire_ids.append(w.id)
    before=analyze(p).nets
    cable=p.create_cable(template,wire_ids[:template.conductor_count],wire_ids[-1] if template.shielded else None)
    assert analyze(p).nets==before
    assert len({analyze(p).net_for((p.wires[w].source.component_id,'connection')) for w in wire_ids})==len(wire_ids)
    with pytest.raises(ValueError,match='one cable'):p.create_cable(template,wire_ids[:template.conductor_count],wire_ids[-1] if template.shielded else None)
    path=tmp_path/'cable.diyilc';save(p,path);assert load(path).model_dump()==p.model_dump()
    p.remove(p.wires[wire_ids[0]].source.component_id)
    assert cable.id not in p.cables
    Project.model_validate(p.model_dump())


def test_wire_physical_and_diagram_dimensions_independent(tmp_path):
    p=make_phase6_demo();w=next(iter(p.wires.values()));before=analyze(p).nets
    w.stripe_type='spiral';w.diagram_style='custom';w.display_thickness_mm=3;w.stripe_angle_degrees=25
    w.custom_conductor_mm=.7
    assert w.conductor_diameter_mm==.7 and w.insulation_mm==1.4
    assert render_strokes(p.wire_path(w),w)[0][1]==3
    assert analyze(p).nets==before
    path=tmp_path/'style.svg';svg(p,path)
    assert w.label in path.read_text(encoding='utf-8')
    invalid=w.model_dump();invalid['custom_conductor_mm']=2
    with pytest.raises(ValidationError,match='cover'):Wire.model_validate(invalid)


def test_trace_and_invalid_reference_diagnostics():
    p,part=pickup_project();a=terminal(part,'coil_a_start');b=terminal(part,'coil_a_finish')
    assert not trace_terminals(p,a,b)['connected']
    w=Wire(source=a,destination=b);p.wires[w.id]=w
    assert trace_terminals(p,a,b)['path']==[(part.id,'coil_a_start'),(part.id,'coil_a_finish')]
    w.destination.terminal_id='invalid'
    report=electrical_validation(p)
    assert not report['structural']['valid'] and report['invalid_references']
    assert report['behavior_analysis']['whole_layout_correctness']=='NOT ESTABLISHED'


def test_ground_domains_and_active_analysis_limits():
    p=make_phase6_demo();d=catalog()['ground.solder_lug'];a=p.add(d.definition_id,d,0,0);b=p.add(d.definition_id,d,10,0)
    for part,domain in [(a,'signal_ground'),(b,'chassis_ground')]:
        n=NamedNet(name='GND',domain=domain,terminals=[terminal(part,'connection')]);p.named_nets[n.id]=n
    assert not trace_terminals(p,terminal(a,'connection'),terminal(b,'connection'))['connected']
    report=electrical_validation(p)
    assert report['structural']['valid']
    emg=next(x for x in p.components.values() if x.definition_id=='pickup.emg.81.solderless')
    assert pickup_topology(p,emg.id)['topology']=='unsupported'


def test_missing_definition_and_bad_switch_state_are_reported():
    p=make_phase6_demo();part=next(iter(p.components.values()));part.definition_id='missing'
    jack=next(x for x in p.components.values() if x.definition_id=='output_jack.neutrik.nmj6hcd2');jack.properties['position']=999
    report=electrical_validation(p)
    assert not report['structural']['valid'] and len(report['diagnostics'])>=2


def test_legacy_catalog_snapshots_and_ids_preserved(tmp_path):
    for key,d in product_catalog().items():
        p=Project();part=p.add(key,d,0,0);path=tmp_path/(key+'.diyilc');save(p,path)
        loaded=load(path)
        assert loaded.definitions[key].model_dump()==d.model_dump()
        assert loaded.components[part.id].id==part.id
        assert set(loaded.definitions[key].terminals)==set(catalog()[key].terminals)


def test_cached_assemblies_use_documented_mount_centers():
    from diyilc.viewport import solids,mesh_mapper
    d=catalog()['pickup.dimarzio.dp100.standard'];p=d.engineering.pickup
    assert p.mounting_points==[(-39.37,0,1),(39.37,0,1)]
    assert all(part.dimensions[2]==16.002 for part in p.physical_parts if part.kind=='bobbin')
    assert all(pole.position[2]==pytest.approx(16.002) for pole in p.poles)
    shapes=list(solids(d));assert len(shapes)>12
    assert mesh_mapper('hex',(4,4,1)) is mesh_mapper('hex',(4,4,1))
    active=catalog()['pickup.emg.81.solderless']
    assert [part.kind for part in active.engineering.pickup.physical_parts]==['cover']
    assert len(list(outlines(active,Project().add(active.definition_id,active,0,0))))==1
