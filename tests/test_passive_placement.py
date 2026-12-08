"""Physical lead installation contracts, including electrical isolation of passive elements."""
from pathlib import Path
import pytest
from pydantic import ValidationError
from diyilc.model import Project,Terminal,catalog,save,load
from diyilc.electrical import analyze,element_connections
from diyilc.passive_demo import installation_demo
from diyilc.validation import trace_terminals

@pytest.mark.parametrize('kind',['pot_case','between_pots','switch_ground'])
def test_installation_roundtrip_and_conductive_leads(kind,tmp_path):
    p=installation_demo(kind);part=next(x for x in p.components.values() if x.passive_leads)
    before=p.definitions[part.definition_id].model_dump();pins=list(part.passive_leads)
    assert not p.wires
    for pin,lead in part.passive_leads.items():
        assert trace_terminals(p,Terminal(component_id=part.id,terminal_id=pin),lead.attachment)['connected']
        assert p.passive_lead_path(part,pin)[-1]==p.endpoint(lead.attachment)
    assert (part.id,pins[1]) not in analyze(p).net_for((part.id,pins[0]))
    assert any(e.kind in ('resistive','capacitive') and e.source[0]==part.id for e in element_connections(p))
    assert len([e for e in element_connections(p) if e.kind=='conductive_lead'])==2
    part.position=(part.position[0]+10,part.position[1]+7,30);part.place(*part.position[:2],90)
    for pin,lead in part.passive_leads.items():
        owner=p.components[lead.attachment.component_id];owner.place(owner.position[0]+5,owner.position[1],45)
        assert p.passive_lead_path(part,pin)[-1]==p.endpoint(lead.attachment)
    assert p.definitions[part.definition_id].model_dump()==before
    path=tmp_path/'installation.diyilc';save(p,path);assert load(path).model_dump()==p.model_dump()


def test_independent_bends_lengths_reassignment_multiple_attachments():
    p=installation_demo('between_pots');part=next(x for x in p.components.values() if x.passive_leads);pin=next(iter(part.passive_leads))
    lead=part.passive_leads[pin];bend=list(lead.controls);lead.max_length_mm=1
    assert p.placement_warnings()
    target=next(x for x in p.components.values() if not x.passive_leads)
    attachment=Terminal(component_id=target.id,terminal_id='case_ground')
    p.reassign_lead(part.id,pin,attachment);assert lead.controls==bend
    other=p.install_passive(part.definition_id,p.definitions[part.definition_id],attachment,Terminal(component_id=target.id,terminal_id='lug_1'))
    assert lead.attachment==next(iter(other.passive_leads.values())).attachment
    with pytest.raises(ValueError,match='own'):p.reassign_lead(part.id,pin,Terminal(component_id=part.id,terminal_id=pin))
    p.remove(target.id);assert lead.attachment is None
    Project.model_validate(p.model_dump())


def test_fixed_manufacturer_body_and_manual_generic_override():
    p=installation_demo('pot_case');part=next(x for x in p.components.values() if x.passive_leads);d=p.definition_for(part)
    assert d.dimensions==(7.2,2.5,6.5)
    original=catalog()[d.definition_id].model_dump()
    part.position=(200,100,30)
    assert d.dimensions==(7.2,2.5,6.5) and catalog()[d.definition_id].model_dump()==original
    p=installation_demo('switch_ground');part=next(x for x in p.components.values() if x.passive_leads);d=p.definition_for(part)
    value=part.properties['resistance_ohms'];package=d.physical_package.model_copy(deep=True);package.dimensions=(15,5,5)
    p.set_package(part.id,package)
    assert p.definition_for(part).dimensions==(15,5,5) and part.properties['resistance_ohms']==value


def test_invalid_lead_and_no_overlap_connection():
    p=installation_demo('pot_case');part=next(x for x in p.components.values() if x.passive_leads);lead=next(iter(part.passive_leads.values()))
    lead.attachment.terminal_id='missing'
    with pytest.raises(ValidationError,match='Unknown passive'):Project.model_validate(p.model_dump())
    lead.attachment=None;lead.endpoint=part.position
    assert len(analyze(p).net_for((part.id,next(iter(part.passive_leads)))))==1


def test_free_endpoints_and_legacy_schema4():
    p=Project();d=catalog()['resistor.generic.metal_film'];part=p.install_passive(d.definition_id,d,(0,0,0),(40,0,0))
    assert all(l.attachment is None for l in part.passive_leads.values())
    assert part.position==(20,0,4) and part.properties['resistance_ohms']==4700
    legacy=Project().model_dump();legacy['format_version']=4
    assert Project.model_validate(legacy).format_version==8
