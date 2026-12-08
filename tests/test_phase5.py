"""Engineering contracts against independently transcribed manufacturer/reference facts."""
import json
from pathlib import Path
from xml.etree.ElementTree import parse
import pytest
from pydantic import ValidationError
from diyilc.model import Project,Terminal,Wire,Cable,NamedNet,catalog,load,save,Definition
from diyilc.engineering import EngineeringData,PropertyEvidence,EvidenceSource,validation_issues,require_verified_definition
from diyilc.electrical import analyze,element_connections
from diyilc.vector import resistor_bands,svg,outlines
from diyilc.wire_geometry import strokes,diagram_segments,stripe_path,length

REFERENCE=json.loads((Path(__file__).parent/'fixtures/phase5_technical_reference.json').read_text(encoding='utf-8-sig'))


def project_pair():
    project=Project()
    d=catalog()['pot.standard.single_gang']
    a=project.add(d.definition_id,d,0,0);b=project.add(d.definition_id,d,80,0)
    return project,a,b


def test_verified_properties_need_traceable_correct_kind_evidence():
    with pytest.raises(ValidationError,match='requires a value and evidence'):
        EngineeringData(properties={'test':PropertyEvidence(value=1,status='VERIFIED_MANUFACTURER')})
    with pytest.raises(ValidationError,match='conditions'):
        EvidenceSource(id='meter',title='Bench check',kind='measurement')
    with pytest.raises(ValidationError,match='Evidence kind'):
        EngineeringData(sources={'s':EvidenceSource(id='s',title='Third-party note',url='https://example.com',kind='secondary')},
                        properties={'test':PropertyEvidence(value=1,status='VERIFIED_MANUFACTURER',sources=['s'])})


def test_manufacturer_variants_and_evidence_integrity():
    definitions=catalog()
    products=[d for d in definitions.values() if d.manufacturer_product and not d.definition_id.startswith(('production82.','production83.','production84.'))]
    assert len(products)==18
    assert len({d.definition_id for d in products})==18
    for d in products:
        assert d.engineering.part_number==d.manufacturer_product.part_number
        Definition.model_validate(d.model_dump())
        assert validation_issues(d)  # No complete-product verification is claimed.
        with pytest.raises(ValueError,match='Cannot promote'):
            require_verified_definition(d)
    d=definitions['pickup.dimarzio.dp100.standard']
    data=d.model_dump();data['physical_package']['dimensions']=(90,40,20)
    with pytest.raises(ValidationError,match='Verified dimensions'):
        Definition.model_validate(data)
    data=d.model_dump();data['engineering']['pickup']['conductors'][0]['color_name']='blue'
    with pytest.raises(ValidationError,match='conflicts'):
        Definition.model_validate(data)
    data=d.model_dump();data['engineering']['pickup']['coils'][0]['start']='nonexistent'
    with pytest.raises(ValidationError,match='unknown terminal'):
        Definition.model_validate(data)


def test_dimarzio_spacing_electrical_and_conductors_match_reference():
    definitions=catalog();facts=REFERENCE['dimarzio']
    standard=definitions['pickup.dimarzio.dp100.standard'];f_spaced=definitions['pickup.dimarzio.dp100.f_spaced']
    for d,span in ((standard,facts['standard_pole_span_inches']),(f_spaced,facts['f_spaced_pole_span_inches'])):
        assert d.engineering.properties['pole_spacing_mm'].value==pytest.approx(span*25.4)
        assert d.properties['dc_resistance_ohms']==facts['resistance_ohms']
        assert d.dimensions[0]==pytest.approx(facts['body_width_inches']*25.4)
        assert len(d.engineering.pickup.poles)==12
        assert {p.style for p in d.engineering.pickup.poles}=={'hex_screw'}
        colors={c.terminal_id:c.color_name for c in d.engineering.pickup.conductors}
        assert colors['coil_a_start']==facts['hot_color']
        assert [colors['coil_a_finish'],colors['coil_b_finish']]==facts['series_link_colors']
        assert colors['coil_b_start']==facts['return_color']
        assert all(c.magnetic_polarity=='unknown' and c.winding_direction=='unknown' for c in d.engineering.pickup.coils)
    assert standard.definition_id!=f_spaced.definition_id
    assert set(standard.terminals)==set(f_spaced.terminals)
    assert standard.engineering.properties['pole_spacing_mm'].value!=f_spaced.engineering.properties['pole_spacing_mm'].value


def test_fender_documented_inductance_is_not_inferred_from_resistance():
    d=catalog()['pickup.fender.texas_special.0992111000.neck'];facts=REFERENCE['fender_texas_neck']
    assert d.properties['dc_resistance_ohms']==facts['resistance_ohms']
    assert d.engineering.properties['inductance_h'].value==facts['inductance_h']
    assert d.engineering.properties['magnetic_polarity'].status=='UNKNOWN'
    assert all(c.color_hex is None for c in d.engineering.pickup.conductors)


def test_active_pickups_have_power_but_no_exposed_coil_ends():
    for key in ('pickup.emg.81.solderless','pickup.emg.85.solderless'):
        d=catalog()[key]
        assert set(d.terminals)=={'signal','ground','power_positive'}
        assert d.engineering.pickup.supply_voltage==9
        assert all(c.start is None and c.finish is None for c in d.engineering.pickup.coils)
        assert 'dc_resistance_ohms' not in d.properties


def test_neutrik_physical_contacts_and_insertion_states_match_drawing():
    d=catalog()['output_jack.neutrik.nmj6hcd2'];facts=REFERENCE['neutrik_nmj6hcd2']
    for terminal,x in facts['pad_reference_x_mm'].items():
        assert d.terminals[terminal][0]-facts['body_length_mm']/2==pytest.approx(x)
        assert d.terminals[terminal+'_normal'][1]-d.terminals[terminal][1]==pytest.approx(facts['pad_row_separation_mm'])
    project=Project();part=project.add(d.definition_id,d,0,0)
    assert d.states==[[tuple(pair) for pair in facts['removed_pairs']],facts['inserted_pairs']]
    for tip,normal in facts['removed_pairs']:
        assert (part.id,normal) in analyze(project).net_for((part.id,tip))
    part.properties['position']=2
    assert analyze(project).switch_contacts==[]
    assert all(len(net)==1 for net in analyze(project).nets)


@pytest.mark.parametrize('gauge',[10,24,30])
def test_awg_dimensions_from_independent_table(gauge):
    p,a,b=project_pair();facts=REFERENCE['awg'][str(gauge)]
    w=Wire(source=Terminal(component_id=a.id,terminal_id='wiper'),destination=Terminal(component_id=b.id,terminal_id='wiper'),awg=gauge,insulation_mm=4)
    assert w.conductor_mm==pytest.approx(facts['diameter_mm'],abs=.001)
    assert w.conductor_area_mm2==pytest.approx(facts['area_mm2'],rel=.003)
    old=w.conductor_mm;w.insulation_mm=6
    assert w.conductor_mm==old


def test_resistor_four_five_six_bands_against_documented_examples():
    d=catalog()['resistor.generic.metal_film'];p=Project();part=p.add(d.definition_id,d,0,0)
    colors={'green':'#42894b','blue':'#346eb1','yellow':'#eaca45','gold':'#c6a454','red':'#bd222b','orange':'#e57930','violet':'#81559d','black':'#282828','brown':'#694222'}
    for resistance,tolerance,count,tcr,key in ((560000,5,4,0,'four_band_560000_5percent'),(237,1,5,0,'five_band_237_1percent'),(4700,1,6,100,'six_band_4700_1percent_100ppm')):
        part.properties.update(resistance_ohms=resistance,tolerance_percent=tolerance,band_count=count,temperature_coefficient_ppm=tcr)
        assert resistor_bands(part)==tuple(colors[name] for name in REFERENCE['resistor_markings'][key])
    part.properties['resistance_ohms']=1234.567
    assert resistor_bands(part)==()  # Never print a rounded, misleading marking.


@pytest.mark.parametrize('stripe',['none','longitudinal','spiral'])
@pytest.mark.parametrize('diagram',['solid','dashed','dotted','custom'])
def test_wire_styles_preserve_connectivity_and_roundtrip(tmp_path,stripe,diagram):
    p,a,b=project_pair()
    w=Wire(source=Terminal(component_id=a.id,terminal_id='wiper'),destination=Terminal(component_id=b.id,terminal_id='lug_1'),stripe_type=stripe,diagram_style=diagram,dash_pattern_mm=[3,1,1,1])
    p.wires[w.id]=w;before=analyze(p)
    rendered=list(strokes(p.wire_path(w),w))
    assert rendered and all(len(path)>=2 and size>0 for path,size,color in rendered)
    if stripe!='none':assert any(color==w.stripe_color for _,_,color in rendered)
    assert analyze(p)==before
    save(p,tmp_path/'styled.diyilc');assert load(tmp_path/'styled.diyilc')==p
    svg(p,tmp_path/'styled.svg')
    root=parse(tmp_path/'styled.svg').getroot()
    assert root.findall('{*}polyline')
    assert all(item.attrib['data-diagram-style']==diagram for item in root.findall('{*}polyline'))


def test_named_ground_domains_crossings_and_nonideal_paths_are_isolated():
    p,a,b=project_pair()
    left=Terminal(component_id=a.id,terminal_id='case_ground');right=Terminal(component_id=b.id,terminal_id='case_ground')
    first=NamedNet(name='GND',domain='signal_ground',terminals=[left])
    other=NamedNet(name='GND',domain='chassis_ground',terminals=[right])
    p.named_nets={first.id:first,other.id:other}
    assert (b.id,'case_ground') not in analyze(p).net_for((a.id,'case_ground'))
    other.domain='signal_ground'
    assert (b.id,'case_ground') in analyze(p).net_for((a.id,'case_ground'))
    assert (a.id,'lug_1') not in analyze(p).net_for((a.id,'wiper'))
    d=catalog()['pickup.dimarzio.dp100.standard'];pickup=p.add(d.definition_id,d,0,100)
    assert any(edge.kind=='pickup_coil' for edge in element_connections(p))
    assert (pickup.id,'coil_a_finish') not in analyze(p).net_for((pickup.id,'coil_a_start'))
    assert (pickup.id,'shield') not in analyze(p).net_for((pickup.id,'coil_a_start'))
    # Two crossing polylines sharing a coordinate still have disjoint terminals.
    w1=Wire(source=left,destination=Terminal(component_id=a.id,terminal_id='wiper'),controls=[(30,30,0)])
    w2=Wire(source=right,destination=Terminal(component_id=b.id,terminal_id='wiper'),controls=[(30,30,0)])
    p.named_nets={};p.wires={w1.id:w1,w2.id:w2}
    assert (b.id,'wiper') not in analyze(p).net_for((a.id,'wiper'))


def test_endpoint_reassignment_and_cable_shield_identity(tmp_path):
    p,a,b=project_pair()
    first=Wire(source=Terminal(component_id=a.id,terminal_id='wiper'),destination=Terminal(component_id=b.id,terminal_id='wiper'),controls=[(30,10,2)])
    shield=Wire(source=Terminal(component_id=a.id,terminal_id='case_ground'),destination=Terminal(component_id=b.id,terminal_id='case_ground'),electrical_function='shield')
    p.wires={first.id:first,shield.id:shield}
    cable=Cable(kind='shielded_single',conductor_wire_ids=[first.id],shield_wire_id=shield.id)
    p.cables[cable.id]=cable
    p.reassign_endpoint(first.id,'source',Terminal(component_id=a.id,terminal_id='lug_1'))
    assert first.controls==[(30,10,2)]
    p.set_waypoint(first.id,0,(20,15,2));assert first.id in p.wires
    assert (a.id,'case_ground') not in analyze(p).net_for((a.id,'lug_1'))
    save(p,tmp_path/'cable.diyilc');assert load(tmp_path/'cable.diyilc')==p
    cable.shield_wire_id=first.id
    with pytest.raises(ValidationError,match='separate wire identity'):
        Project.model_validate(p.model_dump())


def test_multi_section_pots_are_not_normal_three_lug_pots():
    definitions=catalog()
    for kind in ('push_pull','push_push'):
        d=definitions['pot.generic.'+kind]
        assert len(d.terminals)==10 and len(d.states)==2
        assert all(a.startswith('switch_') and b.startswith('switch_') for row in d.states for a,b in row)
    d=definitions['pot.generic.dual_gang'];assert len(d.terminals)==7
    p=Project();part=p.add(d.definition_id,d,0,0)
    part.properties['gang_b_resistance_ohms']=25000
    edges=[e for e in element_connections(p) if e.kind=='resistive']
    assert [e.value_si for e in edges]==[500000,25000]


def test_capacitor_polarity_and_package_value_independence():
    d=catalog()['capacitor.generic.electrolytic'];assert set(d.terminals)=={'positive','negative'}
    p=Project();part=p.add(d.definition_id,d,0,0)
    geometry=d.dimensions;part.properties['capacitance_farads']=1e-6
    assert p.definition_for(part).dimensions==geometry
    assert any(e.kind=='capacitive' for e in element_connections(p))
    assert len(analyze(p).nets)==2


def test_instance_package_override_does_not_claim_original_geometry_evidence():
    d=catalog()['pickup.dimarzio.dp100.standard'];p=Project();part=p.add(d.definition_id,d,0,0)
    package=d.physical_package.model_copy(deep=True);package.dimensions=(72,40,24)
    p.set_package(part.id,package)
    assert p.definition_for(part).engineering.properties['dimensions_mm'].status=='PROVISIONAL'
    assert p.definitions[d.definition_id].engineering.properties['dimensions_mm'].status=='VERIFIED_MANUFACTURER'

def test_all_curated_product_snapshots_roundtrip_and_renderers(tmp_path):
    pytest.importorskip('PySide6')
    pytest.importorskip('vtkmodules')
    from diyilc.viewport import solids,solid
    definitions=catalog()
    project=Project()
    for index,d in enumerate(d for d in definitions.values() if d.manufacturer_product):
        part=project.add(d.definition_id,d,index*100,0)
        assert list(outlines(d,part))
        for primitive,center,size,color in solids(d,part):
            assert solid(primitive,center,size).GetMapper().GetInput().GetNumberOfPoints()>0
    save(project,tmp_path/'products.diyilc')
    assert load(tmp_path/'products.diyilc')==project
    svg(project,tmp_path/'products.svg')
    assert parse(tmp_path/'products.svg').getroot().findall('{*}g')


def test_wire_render_cache_invalidates_paths_and_keeps_nominal_dimensions():
    from diyilc.wire_geometry import render_strokes
    p,a,b=project_pair()
    wire=Wire(source=Terminal(component_id=a.id,terminal_id='wiper'),destination=Terminal(component_id=b.id,terminal_id='wiper'),stripe_type='spiral')
    p.wires[wire.id]=wire
    first=render_strokes(p.wire_path(wire),wire)
    assert render_strokes(p.wire_path(wire),wire) is first
    a.place(10,10,0)
    assert render_strokes(p.wire_path(wire),wire) is not first
    serialized=wire.model_dump()
    assert serialized['conductor_diameter_mm']==wire.conductor_mm
    assert serialized['conductor_area_mm2']==wire.conductor_area_mm2
    assert Wire.model_validate(serialized)==wire
    wire.diagram_style='custom';wire.dash_pattern_mm=[.00001,.00001]
    with pytest.raises(ValidationError,match='too dense'):
        Project.model_validate(p.model_dump())


def test_instance_electrical_override_does_not_inherit_manufacturer_verification():
    d=catalog()['pickup.dimarzio.dp100.standard'];p=Project();part=p.add(d.definition_id,d,0,0)
    part.properties['dc_resistance_ohms']=12000
    effective=p.definition_for(part)
    assert effective.engineering.properties['dc_resistance_ohms'].value==12000
    assert effective.engineering.properties['dc_resistance_ohms'].status=='PROVISIONAL'
    assert p.definitions[d.definition_id].engineering.properties['dc_resistance_ohms'].value==13680
    assert effective.dimensions==d.dimensions
