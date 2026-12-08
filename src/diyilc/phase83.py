"""Independent detailed pickup catalog: explicit circuits, conservative field evidence."""
import json
from functools import lru_cache
from importlib.resources import files

@lru_cache(maxsize=1)
def registry():
    path=files('diyilc').joinpath('assets/production/phase83_registry.json')
    return json.loads(path.read_text()) if path.is_file() else {'assets':[]}

def extend_catalog(definitions):
    from .phase5 import template
    from .model import Definition,ManufacturerProduct
    from .engineering import EngineeringData,EvidenceSource,PropertyEvidence,PickupEngineering,Coil,Conductor,PolePiece
    for r in registry()['assets']:
        key=r['definition_id'];dims=tuple(r['body_dimensions_mm']);pins={k:tuple(v) for k,v in r['terminals'].items()};switch=r['kind']=='toggle'
        sources={'product':EvidenceSource(id='product',title=r['name']+' product / construction reference',url=r['source_url'],accessed='2026-12-04')}
        for name in ('drawing','spacing_source','wiring_source'):
            if r.get(name):sources[name]=EvidenceSource(id=name,title=r['name']+' selected mechanical reference',url=r[name],accessed='2026-12-04')
        props={k:PropertyEvidence(value=json.loads(json.dumps(v)),status='VERIFIED_MANUFACTURER',sources=['product'],locator='Product specification / selected variant') for k,v in r['facts'].items()}
        for k,v in r['dimension_facts'].items():props[k]=PropertyEvidence(value=json.loads(json.dumps(v)),status='VERIFIED_MANUFACTURER',sources=['spacing_source' if k=='pole_pitch_mm' and 'spacing_source' in sources else 'drawing' if 'drawing' in sources else 'product'],category='dimensions',locator='Labeled mechanical callout; inches converted with 25.4')
        for k,v in {'dimensions_mm':list(dims),'terminal_positions_mm':pins,'terminal_roles':{k:k for k in pins},'body_geometry':'Original CAD; fine geometry provisional','mounting_geometry':r['mounts'],'terminal_dimensions_mm':None,'pole_geometry':None,'coil_terminals':None,'conductor_mapping':None}.items():props[k]=PropertyEvidence(value=json.loads(json.dumps(v)),status='PROVISIONAL')
        for k in ('magnetic_polarity','winding_direction','phase_convention','inductance_h'):
            if k not in props:props[k]=PropertyEvidence()
        e=EngineeringData(manufacturer_id='manufacturer.'+r['manufacturer'].lower().replace(' ','_'),model=r['name'],part_number=r['part_number'],product_variant=r['name'],sources=sources,properties=props,limitations=r['limitations'])
        values={'position':1} if switch else {'coil_count':r['coil_count'],'active':False,'magnetic_polarity':'unknown','winding_direction':'unknown'}
        if not switch:
            e.properties['construction']=PropertyEvidence(value=r['construction'],status='PROVISIONAL' if r['kind']=='jazzmaster' else 'VERIFIED_MANUFACTURER',sources=[] if r['kind']=='jazzmaster' else ['product'])
            e.properties['active']=PropertyEvidence(value=False,status='PROVISIONAL')
        if 'resistance' in r:values['dc_resistance_ohms']=r['resistance']
        states=r['facts']['contact_matrix'] if switch else []
        d=template(key,r['name'],'switch' if switch else 'pickup',('Switches' if switch else 'Pickups')+'/Phase 8.3 detailed/'+r['kind'],dims,pins,values,states=states,engineering=e)
        d.visual_asset_id=r['id'];d.physical_package.model_reference=r['file'];d.physical_package.verification='provisional';d.dimension_source='Phase 8.3 original CAD; selected documented fields, provisional fine geometry and lead fan-out'
        for ground in ('claw_ground','baseplate_ground','cover_ground'):
            if ground in pins:d.terminal_labels[ground]=ground.replace('_',' ')+' (functional bond point; factory bond unknown)'
        d.physical_package.orientation='mm, XY cover center, underside z=0; -Y forward, intrinsic X/Y/Z rotations'
        for pin,point in pins.items():
            for axis,v in zip('xyz',point):d.physical_package.mechanical['cad_anchor_'+pin+'_'+axis]=v
        if switch:d.physical_package.mechanical.update(lever_pivot_z_mm=36,lever_step_degrees=15)
        else:
            count=r['coil_count'];four='coil_a_start' in pins
            coils=[Coil(id='coil_a',start='coil_a_start',finish='coil_a_finish'),Coil(id='coil_b',start='coil_b_start',finish='coil_b_finish')] if four else [Coil(id='coil_a',start='hot' if count==1 else None,finish='return' if count==1 else None)]+([Coil(id='coil_b')] if count==2 else [])
            conductors=[]
            mapping={'coil_a_start':('red','#aa3331'),'coil_a_finish':('black','#191b20'),'coil_b_start':('green','#2a6d4c'),'coil_b_finish':('white','#d7d2c6'),'shield':('bare',None)} if r['leads']=='dm_four' else {'coil_a_start':('black','#191b20'),'coil_a_finish':('white','#d7d2c6'),'coil_b_start':('green','#2a6d4c'),'coil_b_finish':('red','#aa3331'),'shield':('bare',None)} if r['leads']=='sd_four' else {}
            # DiMarzio Model P / Area selected wiring is reviewed separately. Unknown manufacturer colors stay unknown.
            for pin in pins:
                color,hexvalue=mapping.get(pin,('Unspecified; visual insulation preset only',None))
                conductors.append(Conductor(terminal_id=pin,color_name=color,color_hex=hexvalue,coil_id='coil_a' if pin.startswith('coil_a') else 'coil_b' if pin.startswith('coil_b') else None,function=pin,evidence_property='conductor_mapping' if mapping else None))
            if r['leads']=='dm_four':
                e.properties['conductor_mapping']=PropertyEvidence(value={p:mapping[p][0] for p in pins},status='VERIFIED_MANUFACTURER',sources=['wiring_source'],category='conductors',locator='Red/black first half or top coil, white/green second half or bottom coil; functional start/finish convention, not winding direction')
            if r['leads']=='sd_four':
                base=definitions[r['base']].engineering
                e.sources.update(base.sources)
                e.properties['conductor_mapping']=base.properties['conductor_mapping'].model_copy(deep=True)
            poles=[];w,depth,h=dims
            if r['pole_style'] not in ('covered','concealed'):
                if r['kind']=='precision':
                    poles=[PolePiece(style='hex_screw',position=(x+(i-1.5)*9.652,y,17.018-.65),dimensions=(4.2,4.2,.8)) for x,y in ((-25,-15),(25,15)) for i in range(4)]
                elif r['kind']=='jazz':poles=[PolePiece(style='magnetic_rod',position=((i-1.5)*r['pitch']+s*2.4,0,h-.6),dimensions=(3.5,3.5,.7)) for i in range(4) for s in (-1,1)]
                elif r['kind']=='rails':poles=[PolePiece(style='blade',position=(0,y,h-.6),dimensions=(54,1.8,1.2)) for y in (-3.5,3.5)]
                else:
                    ys=(-8.4,8.4) if r['kind']=='filtertron' else (0,)
                    style='slotted_screw' if r['pole_style']=='slotted_screw' else 'magnetic_rod'
                    stagger=(0,.3,.9,1,.35,.1) if r['kind']=='tele_bridge' else (0,.4,1.1,1.3,.4,.1) if r['kind']=='stack' else (0,)*6
                    size=(4.1,4.1,.9) if r['kind']=='filtertron' else (4,4,.8) if style=='slotted_screw' else (4.8,4.8,1) if r['kind']=='tele_bridge' else (5,5,.8) if r['kind']=='stack' else (5,5,.5)
                    poles=[PolePiece(style=style,position=((i-2.5)*r['pitch'],y,h-(.6 if r['kind'] in ('jaguar','jazzmaster','stack') else .5)+stagger[i]),dimensions=size) for y in ys for i in range(6)]
            e.pickup=PickupEngineering(construction=r['construction'],pole_style=r['pole_style'],coils=coils,conductors=conductors,poles=poles,topology='Two vertically stacked coils' if r['kind']=='stack' else 'Two separate half coils' if r['kind']=='precision' else 'Two coils, internal series assembly' if count==2 else 'Single coil',mounting_points=[tuple(p) for p in r['mounts']],cable_exit=(w*.28,depth*.38,2.3))
        d.manufacturer_product=ManufacturerProduct(id='product.'+key,manufacturer_id=e.manufacturer_id,part_number=r['part_number'],definition_id=key,package_id=d.physical_package.id,electrical_specification_id=d.electrical_specification.id)
        definitions[key]=Definition.model_validate(d.model_dump())
    return definitions

def make_demo():
    from .model import Project,catalog,Terminal,Wire
    from .phase82 import make_demo as installations
    p=installations();p.name='Phase 8.3 pickup constructions and physical installations';defs=catalog();new=[]
    for i,r in enumerate(registry()['assets']):
        part=p.add(r['definition_id'],defs[r['definition_id']],(i%4)*125,340+(i//4)*100);part.name=r['part_number'];new.append(part)
    # Independent conductors through a common jacket, plus an actual braid ground to pot housing.
    from .phase6 import cable_catalog
    pot=next(v for v in p.components.values() if v.definition_id=='production82.potentiometer.bourns_pdb241_gtr02')
    owner=next(v for v in new if 'tv_classic_neck' in v.definition_id)
    wires=[]
    for pin,target in [('coil_a_start','wiper'),('coil_a_finish','lug_1'),('shield','case_ground')]:
        w=Wire(source=Terminal(component_id=owner.id,terminal_id=pin),destination=Terminal(component_id=pot.id,terminal_id=target),controls=[(50,270,6),(25,120,6)]);p.wires[w.id]=w;wires.append(w.id)
    p.create_cable(cable_catalog()['two_conductor_shielded'],wires[:2],wires[2],name='Two distinct pickup conductors and separate shield')
    owner=new[0];wires=[]
    for pin,target in [('hot','lug_3'),('return','case_ground')]:
        w=Wire(source=Terminal(component_id=owner.id,terminal_id=pin),destination=Terminal(component_id=pot.id,terminal_id=target),controls=[(15,250,4),(10,70,4)],insulation_material='cloth' if pin=='hot' else 'braid');p.wires[w.id]=w;wires.append(w.id)
    p.create_cable(cable_catalog()['braided'],wires[:1],wires[1],name='P90 hot conductor and braided return to pot case')
    return p
