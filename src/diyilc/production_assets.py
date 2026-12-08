"""Runtime registration of completed original GLB assemblies; one shared electrical/component model."""
import base64,json
from functools import lru_cache
from importlib.resources import files
from .model_assets import ModelAsset
from .phase5 import template
from .engineering import EngineeringData,PropertyEvidence

@lru_cache(maxsize=1)
def registry():
    path=files('diyilc').joinpath('assets/production/registry.json')
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {'assets':[]}

@lru_cache(maxsize=64)
def model_binding(asset_id):
    item=asset_record(asset_id)
    payload=files('diyilc').joinpath('assets/production/'+item['file']).read_bytes()
    return ModelAsset(name=asset_id,format='glb',data_base64=base64.b64encode(payload).decode(),units='m',production_id=asset_id,terminal_style='pin' if asset_id.split('.')[0] in ('capacitor','resistor','pickup') else 'eyelet',dynamic_bands=asset_id.startswith('resistor.'),scale_to_package=True,reference_dimensions_mm=tuple(item['body_dimensions_mm']),license_note='Original DIYILC CAD/Python geometry; generic provisional dimensions; no third-party assets')

def asset_record(asset_id):
    from .phase82 import registry as phase82_registry
    from .phase83 import registry as phase83_registry
    from .phase84 import registry as phase84_registry
    return next(a for a in registry()['assets']+phase82_registry()['assets']+phase83_registry()['assets']+phase84_registry()['assets'] if a['id']==asset_id)


def extend_catalog(definitions):
    for item in registry()['assets']:
        key='production.'+item['id'];category=item['id'].split('.')[0]
        base=definitions[item['base']];d=base.model_copy(deep=True)
        d.definition_id=key;d.manufacturer_product=None;d.name='Generic detailed '+item['id'].replace('.',' ').replace('_',' ')
        d.category={'potentiometer':'Potentiometers','capacitor':'Capacitors','resistor':'Resistors','pickup':'Pickups','switch':'Switches','jack':'Output Jacks'}[category]+'/Production models / Generic'
        d.revision=1;d.visual_asset_id=item['id'];d.physical_package.id='package.'+key;d.physical_package.revision=1;d.physical_package.verification='provisional'
        d.dimension_source='Original parametric FreeCAD design; generic provisional geometry, not manufacturer CAD'
        d.physical_package.dimensions=tuple(item['body_dimensions_mm']);d.physical_package.terminals={pin:tuple(point) for pin,point in item['terminals'].items()}
        d.electrical_specification.id='electrical.'+key
        # Functional contact tables/coil IDs come from the existing model, not the mesh.
        d.engineering=EngineeringData(properties={name:PropertyEvidence(status='PROVISIONAL',note='Original generic CAD construction; source photographs are visual references, not dimensional evidence') for name in ('body_geometry','dimensions_mm','terminal_positions_mm','mounting_geometry','visible_appearance')},limitations=['Generic physical construction; not manufacturer-accurate CAD. Electrical section IDs and behavior are inherited from the identified functional template.'])
        if category=='pickup':
            from .engineering import PhysicalPart,PolePiece
            pickup=base.engineering.pickup.model_copy(deep=True)
            pickup.physical_parts=[PhysicalPart(id='bobbin_'+str(i),kind='bobbin',position=(0,y,8.5),dimensions=(67,16,15),color='#26282b') for i,y in enumerate((-9,9))]
            pickup.physical_parts += [PhysicalPart(id='baseplate',kind='baseplate',position=(0,0,.5),dimensions=(70,38,1),color='#adbfc9')]
            pickup.physical_parts += [PhysicalPart(id='tab_'+str(i),kind='mounting_tab',position=(x,0,.5),dimensions=(12,9,1),color='#adbfc9') for i,x in enumerate((-40,40))]
            pickup.poles=[PolePiece(style='slotted_screw' if row else 'round_slug',position=((i-2.5)*9.8,y,15.2 if row else 15.3),dimensions=(4,4,2 if row else 1.5)) for row,y in enumerate((-9,9)) for i in range(6)]
            pickup.mounting_points=[(-40,0,1),(40,0,1)];pickup.cable_exit=(28,17,1)
            d.engineering.pickup=pickup
        if category=='capacitor':d.variant='ceramic'
        if category=='jack':
            d.states=[];d.electrical_specification.contact_matrix=[]
            d.electrical_specification.terminal_roles={pin:pin for pin in item['terminals']}
        definitions[key]=type(d).model_validate(d.model_dump())
    from .phase82 import extend_catalog as phase82_catalog
    from .phase83 import extend_catalog as phase83_catalog
    from .phase84 import extend_catalog as phase84_catalog
    return phase84_catalog(phase83_catalog(phase82_catalog(definitions)))


def make_phase8_demo():
    from .model import Project,catalog,Terminal,Wire
    p=Project(name='Phase 8 original CAD reference batch');defs=catalog()
    parts={}
    for i,item in enumerate(registry()['assets']):
        key='production.'+item['id'];parts[item['id']]=p.add(key,defs[key],(i%3)*100,(i//3)*90)
    if len(parts)>=6:
        pot=parts['potentiometer.24_split'];cap=parts['capacitor.disc_12'];res=parts['resistor.axial_metal_0p25'];switch=parts['switch.blade5_open']
        from .model import PassiveLead
        for part,ends in ((cap,[(pot,'wiper'),(pot,'case_ground')]),(res,[(switch,'pole_a_common'),(pot,'lug_3')])):
            for pin,(owner,target) in zip(p.definition_for(part).terminals,ends):part.passive_leads[pin]=PassiveLead(attachment=Terminal(component_id=owner.id,terminal_id=target))
            part.position=(*part.position[:2],20)
            p.position_body_along_span(part.id,.5)
            if part is cap:part.position=(part.position[0]+12,part.position[1]+3,18)
        w=Wire(source=Terminal(component_id=pot.id,terminal_id='lug_1'),destination=Terminal(component_id=switch.id,terminal_id='pole_b_common'),controls=[(30,35,8),(70,35,8)],stripe_type='spiral',color='#2c5a9c');p.wires[w.id]=w
    return p
