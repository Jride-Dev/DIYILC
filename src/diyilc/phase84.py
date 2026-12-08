"""Independent physical packages, source-scoped circuits and conservative backlog updates."""
import json
from functools import lru_cache
from importlib.resources import files

@lru_cache(maxsize=1)
def registry():
    p=files('diyilc').joinpath('assets/production/phase84_registry.json')
    return json.loads(p.read_text()) if p.is_file() else {'assets':[]}

def blend_transfer(fraction):
    if not 0<=fraction<=1:raise ValueError('Blend fraction must be between zero and one')
    return min(1,2*fraction),min(1,2*(1-fraction))

def extend_catalog(definitions):
    from .engineering import EngineeringData,EvidenceSource,PropertyEvidence
    from .model import Definition,ManufacturerProduct
    for r in registry()['assets']:
        base=definitions[r['base']];d=base.model_copy(deep=True);key=r['definition_id'];kind=r['kind'];pins={p:tuple(v) for p,v in r['terminals'].items()};dims=tuple(r['body_dimensions_mm'])
        d.definition_id=key;d.name=r['name'];d.revision=1;d.visual_asset_id=r['id'];d.dimensions=dims;d.terminals=pins;d.category=('Potentiometers' if d.shape=='pot' else 'Switches' if d.shape=='switch' else 'Output Jacks' if d.shape=='jack' else 'Capacitors')+'/Phase 8.4 detailed/'+kind
        d.physical_package.id='package.'+key;d.physical_package.dimensions=dims;d.physical_package.terminals=pins;d.physical_package.model_reference=r['file'];d.physical_package.verification='provisional';d.physical_package.mechanical={}
        for pin,point in pins.items():
            for axis,value in zip('xyz',point):d.physical_package.mechanical['cad_anchor_'+pin+'_'+axis]=value
        d.physical_package.orientation='mm; package XY center; z=0 at potentiometer can underside, blade datum, capacitor underside or Neutrik PCB terminal tips; -Y forward; intrinsic X/Y/Z rotations. Body and complete assembly bounds recorded separately.'
        if kind in ('electrolytic','axial_film'):d.physical_package.mechanical['marking_style']='radial_electrolytic' if kind=='electrolytic' else 'axial_film'
        d.electrical_specification.id='electrical.'+key;d.electrical_specification.terminal_roles={p:p for p in pins};d.electrical_specification.verification='provisional';d.properties.update(r['values']);d.terminal_labels={p:p.replace('_',' ') for p in pins}
        if kind=='push_push':d.states=[[('switch_common','switch_throw_1')],[('switch_common','switch_throw_2')]]
        if kind=='barrel':d.states=[];d.variant='barrel'
        if kind=='push_pull':d.states=[[(f'switch_{p}_common',f'switch_{p}_throw_{n}') for p in ('a','b')] for n in (1,2)]
        if kind in ('concentric','blend','pcb_pot'):d.states=[]
        d.electrical_specification.contact_matrix=d.states;d.electrical_specification.values=d.properties.copy()
        source=EvidenceSource(id='phase84_product',title=r['name']+' selected product documentation',url=r['source_url'],accessed='2026-12-04')
        e=EngineeringData(manufacturer_id='manufacturer.'+r['manufacturer'].lower().replace(' ','_'),model=r['name'],part_number=r['part_number'],product_variant=r['name'],sources={source.id:source},limitations=r['limitations']);d.engineering=e
        for prop,value in r['facts'].items():e.properties[prop]=PropertyEvidence(value=value,status='VERIFIED_MANUFACTURER',sources=[source.id],locator=r['fact_locator'])
        for prop,value in {'dimensions_mm':list(dims),'terminal_positions_mm':r['terminals'],'terminal_roles':{p:p for p in pins},'body_geometry':'Original CAD exterior','mounting_geometry':'Uncalled fine dimensions provisional','terminal_dimensions_mm':None,'contact_matrix':json.loads(json.dumps(d.states))}.items():
            e.properties[prop]=PropertyEvidence(value=value,status='PROVISIONAL')
        if kind in ('push_pull','push_push','concentric','blend','pcb_pot'):
            sections=[['lug_1','wiper','lug_3']]
            if kind in ('concentric','blend'):sections.append(['gang_b_lug_1','gang_b_wiper','gang_b_lug_3'])
            e.properties['sections']=PropertyEvidence(value=sections,status='PROVISIONAL',note='Independent circuit sections; physical orientation remains separately scoped')
            d.variant='phase84_pot'
        if kind=='blend':
            blend=EvidenceSource(id='blend_curves',title='Bourns blend-balance application note',url='https://bourns.com/docs/technical-documents/technical-library/anwendungsbeschreibung-blend-balance-potis-bourns-pdb182-f%C3%BCr-gitarren.pdf',accessed='2026-12-04');e.sources[blend.id]=blend
            e.properties['blend_transfer_curves']=PropertyEvidence(value={'M':[[0,0],[.5,1],[1,1]],'N':[[0,1],[.5,1],[1,0]]},status='VERIFIED_MANUFACTURER',sources=[blend.id],locator='Figure 1 M and N output curves; does not certify arbitrary blend tapers')
        if kind=='switched_stereo':
            # Preserve the existing independently sourced pin map and insertion behavior verbatim.
            e.sources.update(base.engineering.sources)
            for prop in ('terminal_positions_mm','terminal_roles','terminal_count','contact_matrix','state_labels','dimensions_mm'):e.properties[prop]=base.engineering.properties[prop].model_copy(deep=True)
            d.electrical_specification.verification=base.electrical_specification.verification
        if d.shape=='switch':d.physical_package.mechanical.update(lever_pivot_z_mm=25,lever_step_degrees=22.5 if kind=='four_way' else 15)
        d.dimension_source='Phase 8.4 original detailed CAD; named manufacturer fields only; uncalled fine geometry and lug coordinates provisional'
        d.manufacturer_product=ManufacturerProduct(id='product.'+key,manufacturer_id=e.manufacturer_id,part_number=r['part_number'],definition_id=key,package_id=d.physical_package.id,electrical_specification_id=d.electrical_specification.id)
        definitions[key]=Definition.model_validate(d.model_dump())
    # No-load differs electrically, with an explicitly provisional existing exterior proxy.
    key='production84.potentiometer.fender_noload';d=definitions['production82.potentiometer.bourns_pdb241_gtr02'].model_copy(deep=True);d.definition_id=key;d.name='Fender 0990833000 no-load / existing exterior proxy';d.category='Potentiometers/Phase 8.4 detailed/No-load reuse variant';d.properties.update(resistance_ohms=250000,no_load=True,at_no_load_stop=False,pot_type='no_load');d.electrical_specification.id='electrical.'+key;d.electrical_specification.values=d.properties.copy();d.physical_package.id='package.'+key
    source=EvidenceSource(id='fender_noload',title='Fender 250k no-load solid shaft',url='https://www.fender.com/products/250k-no-load-solid-shaft-potentiometer',accessed='2026-12-04')
    d.engineering=EngineeringData(manufacturer_id='manufacturer.fender',model=d.name,part_number='0990833000',sources={source.id:source},properties={'resistance_ohms':PropertyEvidence(value=250000,status='VERIFIED_MANUFACTURER',sources=[source.id]),'no_load':PropertyEvidence(value=True,status='VERIFIED_MANUFACTURER',sources=[source.id]),'dimensions_mm':PropertyEvidence(value=list(d.dimensions),status='PROVISIONAL'), 'sections':PropertyEvidence(value=[['lug_1','wiper','lug_3']],status='PROVISIONAL'),'visible_appearance':PropertyEvidence(status='PROVISIONAL',note='Reused conventional plain-shaft exterior, not verified Fender package')},limitations=['No new mesh counted; existing Bourns exterior is an explicit provisional visual proxy. Factory package dimensions not established.'])
    d.manufacturer_product=ManufacturerProduct(id='product.'+key,manufacturer_id='manufacturer.fender',part_number='0990833000',definition_id=key,package_id=d.physical_package.id,electrical_specification_id=d.electrical_specification.id);definitions[key]=Definition.model_validate(d.model_dump())
    for key in ('production83.pickup.tv_classic_neck','production83.pickup.tv_classic_bridge'):
        if key in definitions:
            e=definitions[key].engineering;source=EvidenceSource(id='tv_four_conductor',title='TV Jones official regional four-conductor parallel wiring diagram',url='https://www.kandashokai.co.jp/flos/tv_jones/installation/pu_wire_4con.jpg',accessed='2026-12-04');e.sources[source.id]=source
            e.properties['documented_four_conductor_pairs']=PropertyEvidence(value=[['red','white'],['black','green']],status='VERIFIED_MANUFACTURER',sources=[source.id],category='conductors',locator='Two labeled coil wire pairs; physical row-to-functional A/B correspondence remains unresolved')
            e.properties['documented_parallel_connections']=PropertyEvidence(value={'negative':['red','black'],'positive':['white','green'],'shield':'ground'},status='VERIFIED_MANUFACTURER',sources=[source.id],category='conductors')
    return definitions

def make_demo():
    from .model import Project,catalog,Terminal,Wire,PassiveLead
    p=Project(name='Phase 8.4 advanced controls and passive installations');defs=catalog();parts=[]
    for i,r in enumerate(registry()['assets']):parts.append(p.add(r['definition_id'],defs[r['definition_id']],(i%4)*100,(i//4)*100))
    pot=parts[0]
    for part in parts[-2:]:
        for pin,target in zip(p.definition_for(part).terminals,('wiper','case_ground')):part.passive_leads[pin]=PassiveLead(attachment=Terminal(component_id=pot.id,terminal_id=target))
        p.position_body_along_span(part.id,.5);part.position=(part.position[0]+16,part.position[1]+3,40 if part is parts[-2] else 28)
    # Additional familiar installations and treble bleed, using unchanged catalog values.
    for i,key in enumerate(('production82.capacitor.disc75','production82.resistor.mrs25')):
        d=defs[key];a=p.add(key,d,50,50+i*30)
        for pin,target in zip(d.terminals,('lug_1','wiper')):a.passive_leads[pin]=PassiveLead(attachment=Terminal(component_id=pot.id,terminal_id=target))
        p.position_body_along_span(a.id,.5);a.position=(*a.position[:2],45+i*20)
    # A capacitor between independent pots and a resistor from switch common to ground.
    for key,targets,height in (
        ('production84.capacitor.cde150',((parts[2],'wiper'),(parts[3],'wiper')),48),
        ('production82.resistor.mrs25',((parts[5],'pole_a_common'),(pot,'case_ground')),36)):
        a=p.add(key,defs[key],0,0)
        for pin,(owner,target) in zip(defs[key].terminals,targets):a.passive_leads[pin]=PassiveLead(attachment=Terminal(component_id=owner.id,terminal_id=target))
        p.position_body_along_span(a.id,.5);a.position=(*a.position[:2],height)
    for first,last in ((pot,parts[1]),(parts[1],parts[2])):
        wire=Wire(source=Terminal(component_id=first.id,terminal_id='case_ground'),destination=Terminal(component_id=last.id,terminal_id='case_ground'),controls=[(first.position[0]+40,-25,8)],color='#637882');p.wires[wire.id]=wire
    return p
