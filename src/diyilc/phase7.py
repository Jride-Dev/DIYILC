"""Small, explicitly generic Phase 7 reference models; no manufacturer accuracy promotion."""
from .phase5 import template
from .engineering import EngineeringData,PickupEngineering,Coil,PolePiece,PhysicalPart,PropertyEvidence


def extend_catalog(definitions):
    key='pickup.generic.covered_screw_slug'
    terminals={name:(x,24,2) for name,x in zip(('coil_a_start','coil_a_finish','coil_b_start','coil_b_finish','shield'),(-8,-4,0,4,8))}
    poles=[PolePiece(style='slotted_screw' if row else 'round_slug',position=((i-2.5)*10,6.35 if row else -6.35,17 if row else 15),dimensions=(4,4,1)) for row in (0,1) for i in range(6)]
    pickup=PickupEngineering(construction='humbucker',pole_style='mixed_slug_screw',coils=[Coil(id='a',start='coil_a_start',finish='coil_a_finish'),Coil(id='b',start='coil_b_start',finish='coil_b_finish')],poles=poles,
        physical_parts=[PhysicalPart(id='cover',kind='cover',position=(0,0,8.5),dimensions=(70,38,17),color='#adbfc9'),PhysicalPart(id='baseplate',kind='baseplate',position=(0,0,.5),dimensions=(70,38,1),color='#a7a99f'),*[PhysicalPart(id='tab_'+str(i),kind='mounting_tab',position=(x,0,.5),dimensions=(10,6,1),color='#adbfc9') for i,x in enumerate((-40,40))]],mounting_points=[(-40,0,1),(40,0,1)],cable_exit=(30,17,0))
    e=EngineeringData(pickup=pickup,properties={name:PropertyEvidence(status='PROVISIONAL',note='Generic illustrative configuration; not manufacturer CAD or sourced dimensions') for name in ('dimensions_mm','pole_geometry','physical_parts','mounting_geometry','coil_terminals','construction')},limitations=['Generic covered screw/slug illustration. Slugs are concealed below the cover. All geometry is provisional.'])
    d=template(key,'Generic covered screw/slug humbucker','pickup','Pickups/Generic / Custom',(70,38,17),terminals,{'coil_count':2,'active':False,'magnetic_polarity':'unknown','winding_direction':'unknown'},engineering=e)
    d.color='#adbfc9';definitions[key]=d;return definitions


def make_phase7_demo():
    from .passive_demo import installation_demo
    from .model import catalog,Wire,Terminal
    p=installation_demo('pot_case');p.name='Phase 7 geometry, materials and physical placement';defs=catalog()
    second=installation_demo('switch_ground')
    p.definitions.update(second.definitions)
    for part in second.components.values():
        part.position=(part.position[0]+100,part.position[1],part.position[2])
        for lead in part.passive_leads.values():
            lead.controls=[(x+100,y,z) for x,y,z in lead.controls];lead.endpoint=(lead.endpoint[0]+100,*lead.endpoint[1:])
    p.components.update(second.components)
    for key,x,y in [('pickup.generic.covered_screw_slug',0,85),('pickup.seymour_duncan.shr1.bridge',110,85),('switch.blade.3way.conventional',200,85),('output_jack.switchcraft.11',240,0)]:p.add(key,defs[key],x,y)
    parts=list(p.components.values());first=parts[0];switch=next(c for c in parts if c.definition_id=='switch.blade.3way.conventional')
    for i,pin in enumerate(('lug_1','lug_3')):
        wire=Wire(source=Terminal(component_id=first.id,terminal_id=pin),destination=Terminal(component_id=switch.id,terminal_id=list(defs[switch.definition_id].terminals)[i]),controls=[(60,35+i*12,5),(180,35+i*12,5)],color=('#c83e32','#235a9c')[i],stripe_type='spiral' if i else 'none',stripped_start_mm=3,stripped_end_mm=3,diagram_style='dashed' if i else 'solid')
        p.wires[wire.id]=wire
    return p

def make_hybrid_demo():
    import base64
    from importlib.resources import files
    from .passive_demo import installation_demo
    from .model_assets import ModelAsset
    p=installation_demo('between_pots');p.name='Phase 7 authored hybrid body plus independent leads'
    part=next(c for c in p.components.values() if c.passive_leads)
    package=p.definition_for(part).physical_package.model_copy(deep=True);package.dimensions=(10,6,2);p.set_package(part.id,package)
    part.model_asset=ModelAsset(name='DIYILC authored 10x6x2 mm box',format='gltf',units='m',data_base64=base64.b64encode(files('diyilc').joinpath('assets/phase7_sample.gltf').read_bytes()).decode(),license_note='Original DIYILC illustrative fixture; not manufacturer CAD')
    return p
