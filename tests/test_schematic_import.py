import json
from pathlib import Path
import pytest
from diyilc.schematic_import import read_source,sexpr,parse_schematic,source_reference
from diyilc.schematic_layout import generate_project,compare_source
from diyilc.schematic_values import normalize_value
from diyilc.model import save,load,Wire,Terminal,NamedNet

FIXTURES=Path(__file__).parents[1]/'src/diyilc/assets/schematics'

@pytest.mark.parametrize('path',sorted(FIXTURES.glob('*.xml')),ids=lambda p:p.stem)
def test_authored_circuits_match_independent_oracle(path,tmp_path):
    ir=read_source(path);oracle=json.loads(path.with_suffix('.expected.json').read_text())
    assert {ref:c.value_text for ref,c in ir.components.items()}=={ref:c['value'] for ref,c in oracle['components'].items()}
    assert {frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets}=={frozenset(n) for n in oracle['nets']}
    assert {ref:set(c.pins) for ref,c in ir.components.items()}=={ref:set(c['pins']) for ref,c in oracle['components'].items()}
    p=generate_project(ir,acknowledged=True);assert compare_source(p)['connectivity_match']
    assert not compare_source(p)['physical_packages_resolved']
    save(p,tmp_path/'import.diyilc');reopened=load(tmp_path/'import.diyilc')
    assert reopened.model_dump()==p.model_dump();assert compare_source(reopened)['connectivity_match']
    assert ir.source.content_base64==reopened.imported_schematic.ir.source.content_base64
    if path.stem.startswith('F'):assert any('High-voltage' in w for w in p.imported_schematic.warnings)

@pytest.mark.parametrize('text,unit,value',[('4k7','Ω',4700),('2R2','Ω',2.2),('1M','Ω',1e6),('100nF','F',1e-7),('2µ2','F',2.2e-6),('10 uF','F',1e-5),('9V','V',9),('1e-9F','F',1e-9)])
def test_values(text,unit,value):assert normalize_value(text,unit)==pytest.approx(value)

def test_disconnect_short_value_and_unknown_package():
    ir=read_source(FIXTURES/'C_primary_booster.xml')
    assert ir.components['Q1'].pins['11'].function=='base'
    assert ir.components['B1'].pins['1'].function=='positive'
    with pytest.raises(ValueError,match='Review'):generate_project(ir)
    p=generate_project(ir,acknowledged=True);p.wires.pop(next(iter(p.wires)))
    assert not compare_source(p)['connectivity_match']
    p=generate_project(ir,acknowledged=True);link=p.imported_schematic
    w=Wire(source=Terminal(component_id=link.component_ids['B1'],terminal_id='1'),destination=Terminal(component_id=link.component_ids['B1'],terminal_id='2'));p.wires[w.id]=w
    assert compare_source(p)['unexpected_nets']
    p=generate_project(ir,acknowledged=True);p.components[p.imported_schematic.component_ids['R1']].properties['resistance_ohms']=1
    assert 'R1: electrical value changed' in compare_source(p)['issues']

def schematic(body):
    text='''(kicad_sch (version 20250114) (generator "independent_test")
    (lib_symbols (symbol "Device:R" (symbol "R_1_1"
    (pin passive line (at -5 0 0) (name "~") (number "1"))
    (pin passive line (at 5 0 180) (name "~") (number "2")))))
    '''+body+')'
    return parse_schematic(source_reference('authored.kicad_sch',text.encode(),'kicad_schematic'),sexpr(text))

def test_crossing_does_not_connect_but_explicit_junction_does():
    body='''(symbol (lib_id "Device:R") (at 0 0 0) (unit 1) (property "Reference" "R1") (property "Value" "1k"))
    (symbol (lib_id "Device:R") (at 20 0 90) (unit 1) (property "Reference" "R2") (property "Value" "2k"))
    (wire (pts (xy 5 0) (xy 30 0))) (wire (pts (xy 20 -5) (xy 20 5)))'''
    ir=schematic(body)
    # R2 pins are endpoints at Y +/-5; R1 right pin is X5,Y0. Crossing is X20,Y0.
    assert not any({'R1:2','R2:1'}<=set(p.reference+':'+p.pin for p in n.pins) for n in ir.nets)
    ir=schematic(body+'(junction (at 20 0))')
    assert any({'R1:2','R2:1'}<=set(p.reference+':'+p.pin for p in n.pins) for n in ir.nets)

def test_labels_and_no_connect():
    ir=schematic('''(symbol (lib_id "Device:R") (at 0 0 0) (unit 1) (property "Reference" "R1") (property "Value" "1k"))
    (symbol (lib_id "Device:R") (at 30 0 0) (unit 1) (property "Reference" "R2") (property "Value" "2k"))
    (label "GND" (at 5 0)) (global_label "GND" (at 25 0)) (no_connect (at -5 0))''')
    assert ir.components['R1'].pins['1'].no_connect
    assert any(n.domain=='signal_ground' and len(n.pins)==2 for n in ir.nets)

@pytest.mark.parametrize('body',['(sheet (at 0 0))','(bus (pts (xy 0 0) (xy 1 0)))','(symbol (lib_id "Device:R") (mirror x))'])
def test_unsupported_source_electrical_constructs_fail(body):
    with pytest.raises(ValueError):schematic(body)

def test_malicious_xml_and_unbalanced_source(tmp_path):
    path=tmp_path/'evil.xml';path.write_text('<!DOCTYPE foo [<!ENTITY x SYSTEM "file:///secret">]><export/>')
    with pytest.raises(ValueError,match='DTD'):read_source(path)
    with pytest.raises(ValueError):sexpr('(root (unterminated)')

def test_same_named_distinct_nets_do_not_alias():
    ir=read_source(FIXTURES/'A_passive.xml')
    for n in ir.nets:n.name='SAME'
    assert compare_source(generate_project(ir,acknowledged=True))['connectivity_match']

def test_pin_mapping_requires_explicit_inventory():
    ir=read_source(FIXTURES/'A_passive.xml');p=generate_project(ir,acknowledged=True)
    d=p.definitions['import:R1'];ir.components['R1'].package_choice='selected'
    with pytest.raises(ValueError,match='pin map'):generate_project(ir,{'selected':d},True)
    ir.components['R1'].pin_map={'1':'1','2':'2'}
    assert compare_source(generate_project(ir,{'selected':d},True))['connectivity_match']

@pytest.mark.parametrize('suffix',['.net','.kicad_sch'])
def test_primary_alternate_serializations_against_oracle(suffix):
    ir=read_source(FIXTURES/('C_primary_booster'+suffix))
    expected=json.loads((FIXTURES/'C_primary_booster.expected.json').read_text())
    assert {frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets}=={frozenset(n) for n in expected['nets']}
    assert ir.components['Q1'].pins['22'].function=='collector'
    assert compare_source(generate_project(ir,acknowledged=True))['connectivity_match']

def test_existing_engine_passives_are_nonideal():
    from diyilc.electrical import element_connections
    p=generate_project(read_source(FIXTURES/'A_passive.xml'),acknowledged=True)
    elements=element_connections(p)
    assert next(e.value_si for e in elements if e.kind=='resistive')==4700
    assert next(e.value_si for e in elements if e.kind=='capacitive')==pytest.approx(1e-7)
    assert compare_source(p)['connectivity_match']

def test_domain_and_pin_function_edits_detected():
    p=generate_project(read_source(FIXTURES/'C_primary_booster.xml'),acknowledged=True)
    next(iter(p.named_nets.values())).domain='protective_earth'
    p.definitions['import:B1'].electrical_specification.terminal_roles['1']='negative'
    report=compare_source(p)
    assert not report['connectivity_match']
    assert any('polarity changed' in issue for issue in report['issues'])
    assert any('domain changed' in issue for issue in report['issues'])

def test_multiple_symbol_units_preserve_explicit_supply_pins():
    text='''(kicad_sch (lib_symbols (symbol "Amplifier_Operational:AuthoredDual"
    (symbol "AuthoredDual_1_1" (pin input line (at 0 0 0) (name "+") (number "3")))
    (symbol "AuthoredDual_2_1" (pin input line (at 0 0 0) (name "-") (number "6")))
    (symbol "AuthoredDual_3_1" (pin power_in line (at 0 0 0) (name "V+") (number "8")))))
    (symbol (lib_id "Amplifier_Operational:AuthoredDual") (unit 1) (at 0 0 0) (property "Reference" "U1") (property "Value" "Dual"))
    (symbol (lib_id "Amplifier_Operational:AuthoredDual") (unit 2) (at 40 0 0) (property "Reference" "U1") (property "Value" "Dual"))
    (symbol (lib_id "Amplifier_Operational:AuthoredDual") (unit 3) (at 80 0 0) (property "Reference" "U1") (property "Value" "Dual"))
    (label "VCC" (at 80 0)))'''
    ir=parse_schematic(source_reference('dual.kicad_sch',text.encode(),'kicad_schematic'),sexpr(text))
    assert set(ir.components)=={'U1'};assert set(ir.components['U1'].pins)=={'3','6','8'}
    assert ir.components['U1'].pins['8'].function=='positive_supply'
    assert next(n for n in ir.nets if n.name=='VCC').domain=='power'

def test_no_automatic_voltage_to_rail_connection():
    ir=read_source(FIXTURES/'C_primary_booster.xml')
    battery=ir.components['B1'];battery.value_text='9V';battery.normalized_value=9
    ir.nets[0].pins=[p for p in ir.nets[0].pins if p.reference!='B1']
    p=generate_project(ir,acknowledged=True)
    from diyilc.electrical import analyze
    cid=p.imported_schematic.component_ids['B1']
    assert len(analyze(p).net_for((cid,'1')))==1

@pytest.mark.parametrize('reference',['R?','R1'])
def test_unannotated_or_duplicate_placed_references_fail(reference):
    placed='(symbol (lib_id "Device:R") (unit 1) (at 0 0 0) (property "Reference" "'+reference+'") (property "Value" "1k"))'
    with pytest.raises(ValueError,match='Unannotated|Duplicate'):schematic(placed+placed)
