"""Revisioned engineering updates; saved snapshots are never replaced automatically."""
from .engineering import EvidenceSource, PropertyEvidence, PhysicalPart
from .model import Definition, ManufacturerProduct, CableDefinition
from .phase5 import template
from .phase4 import pot_package


def fact(value,source,locator='',category='electrical'):
    return PropertyEvidence(value=value,status='VERIFIED_MANUFACTURER',sources=[source],locator=locator,category=category)


def new_products():
    records=[
      ('potentiometer.cts.450gt24k504b4s','CTS 450GT24K504B4S','pot',(23.8,23.8,11.3),pot_package(24).terminals,
       {'resistance_ohms':500000,'tolerance_percent':20,'taper':'audio','pot_type':'standard','no_load':False,'at_no_load_stop':False},
       'cts','450GT24K504B4S','https://www.ctscorp.com/Files/DataSheets/Potentiometers/Potentiometer-450G-datasheet.pdf','Rev B 2020-10-07',
       [('resistance_ohms',500000,'p1 code 504'),('tolerance_percent',20,'p1 code B'),('taper_midpoint_ratio',.15,'p1 taper 4'),('shaft_total_length_mm',12.7,'p1 code 4'),('shaft_diameter_mm',6.0,'p2 split shaft K'),('bushing_length_mm',6.35,'p1 code 2'),('body_diameter_mm',23.8,'p2 drawing'),('body_depth_mm',11.3,'p2 drawing')]),
      ('capacitor.wima.mks2c022201a00','WIMA MKS 2 22 nF 63 V (suffix unspecified)','cap',(7.2,2.5,6.5),{'a':(-2.5,0,0),'b':(2.5,0,0)},
       {'capacitance_farads':22e-9,'voltage_rating':63,'tolerance_percent':0,'dielectric':'polyester','polarity':'nonpolar'},
       'wima','MKS2C022201A00____','https://wima.de/wp-content/uploads/media/e_WIMA_MKS_2.pdf','03.26',
       [('capacitance_farads',22e-9,'p2 .022 / 63 V row'),('voltage_rating',63,'p2 .022 / 63 V row'),('dimensions_mm',[7.2,2.5,6.5],'p2 W/H/L row'),('lead_pitch_mm',5,'p2 PCM'),('dielectric','polyester','p1 PET')]),
      ('output_jack.switchcraft.11','Switchcraft 11 open mono jack','jack',(25.78,14.3,25.4),{'tip':(10,6,3),'sleeve':(-8,6,3)},
       {'plug_inserted':False},'switchcraft','11','https://www.switchcraft.com/assets/1/24/11_cd.pdf','Rev F 2026-07-17',
       [('bushing_thread','3/8-32 UNEF-2A','p1 thread callout')])]
    result={}
    for key,name,shape,dims,terminals,values,maker,number,url,revision,facts in records:
        d=template(key,name,shape,{'pot':'Potentiometers','cap':'Capacitors/Film','jack':'Output Jacks'}[shape],dims,terminals,values)
        e=d.engineering;e.manufacturer_id="manufacturer."+maker;e.model=name;e.part_number=number
        e.product_variant='Partial documentation; unspecified details remain provisional'
        source=EvidenceSource(id=maker+'_phase6',title=name+' manufacturer datasheet',url=url,revision=revision)
        e.sources[source.id]=source
        e.limitations=['Procedural appearance, mounting outline and lug coordinates remain provisional. Only individually sourced facts are documented.']
        e.properties['body_geometry']=PropertyEvidence(status='PROVISIONAL')
        e.properties['mounting_geometry']=PropertyEvidence()
        for prop,value,locator in facts:e.properties[prop]=fact(value,source.id,locator,'dimensions' if prop.endswith('_mm') else 'electrical')
        d.manufacturer_product=ManufacturerProduct(id='product.'+key,manufacturer_id=e.manufacturer_id,part_number=number,definition_id=key,package_id=d.physical_package.id,electrical_specification_id=d.electrical_specification.id)
        if maker=='cts':
            d.physical_package.mechanical.update(shaft_diameter_mm=6.0,shaft_length_mm=6.35,bushing_length_mm=6.35,shaft_type='split')
            e.properties['lug_roles']=fact({'lug_1':'CCW','wiper':'wiper','lug_3':'CW'},source.id,'p2 circuit','terminals')
        if maker=='wima':
            d.color='#ba2833'
            e.properties['tolerance_percent']=PropertyEvidence(note='Tolerance / packing suffix unspecified; zero is unknown sentinel')
        if maker=='switchcraft':
            e.properties['terminal_roles']=fact(d.electrical_specification.terminal_roles,source.id,'p1 TIP / SLEEVE','terminals')
            e.properties['contact_matrix']=fact([],source.id,'p1 unswitched TS construction','switch_contacts')
        result[key]=Definition.model_validate(d.model_dump())
    return result


def extend_catalog(definitions):
    result=dict(definitions)
    for key,original in definitions.items():
        if not original.manufacturer_product:continue
        d=original.model_copy(deep=True);pickup=d.engineering.pickup
        if pickup:
            w,depth,h=d.dimensions
            height=d.engineering.properties.get('body_height_mm');body_h=height.value if height and height.value else h
            if pickup.construction=='precision_split_coil':
                parts=[PhysicalPart(id='bobbin_'+str(i),kind='bobbin',position=(x,y,body_h/2),dimensions=(w/2,depth*.55,body_h)) for i,(x,y) in enumerate(((-w/4,-depth*.225),(w/4,depth*.225)))]
            elif pickup.active or pickup.pole_style in ('covered','concealed'):
                parts=[PhysicalPart(id='cover',kind='cover',position=(0,0,body_h/2),dimensions=(w,depth,body_h))]
            elif len(pickup.coils)==2:
                parts=[PhysicalPart(id='bobbin_'+str(i),kind='bobbin',position=(0,y,body_h/2),dimensions=(w,depth*.48,body_h)) for i,y in enumerate((-depth/4,depth/4))]
            else:parts=[PhysicalPart(id='housing',kind='housing',position=(0,0,body_h/2),dimensions=(w,depth,body_h))]
            mounting=d.engineering.properties.get('mounting_centers_mm')
            if mounting and mounting.value:
                pickup.mounting_points=[(-mounting.value/2,0,1),(mounting.value/2,0,1)]
                reach=mounting.value/2+3-w/2
                for i,x in enumerate((-1,1)):parts.append(PhysicalPart(id='tab_'+str(i),kind='mounting_tab',position=(x*(w/2+reach/2),0,.5),dimensions=(reach,6,1),color='#adbfc9'))
            pickup.physical_parts=parts
            if height and height.value:
                for pole in pickup.poles:pole.position=(pole.position[0],pole.position[1],body_h+pole.position[2]-h)
            d.engineering.properties['physical_parts']=PropertyEvidence(value=[p.model_dump(mode='json') for p in parts],status='PROVISIONAL',category='appearance',note='Separate procedural parts; wall thickness, mounting outline and materials remain provisional. Documented body height / mount centers applied when available.')
            if key=='pickup.seymour_duncan.sh4.bridge.4c.uncovered':
                for pole in pickup.poles:pole.position=(pole.position[0],6.35 if pole.position[1]>0 else -6.35,pole.position[2])
                d.engineering.properties['pole_row_separation_mm']=fact(12.7,'sd_hb_dims','.500 inch row separation','dimensions')
            d.revision=2;d.physical_package.revision=2
        if key=='potentiometer.bourns.pdb183_gtr01_504a2':
            source=EvidenceSource(id='bourns_2025',title='Bourns PDB183-GTR datasheet',revision='07/25',url='https://www.bourns.com/docs/Product-Datasheets/PDB183-GTR.pdf')
            d.engineering.sources[source.id]=source
            d.properties['taper']='audio';d.electrical_specification.values['taper']='audio'
            d.engineering.properties['taper']=fact('audio',source.id,'p4 A2=(10A)')
            d.engineering.properties['taper_midpoint_ratio']=fact(.10,source.id,'p4 A2=(10A)')
            d.revision=2;d.electrical_specification.revision=2
        result[key]=Definition.model_validate(d.model_dump())
    result.update(new_products());result.update(prails_product(definitions));return result


def cable_catalog():
    return {kind:CableDefinition(id='cable.generic.'+kind,name=kind.replace('_',' ').title(),kind=kind,conductor_count=count,shielded=shield) for kind,count,shield in (
        ('hookup',1,False),('shielded_single',1,True),('coaxial',1,True),('two_conductor_shielded',2,True),('four_conductor_pickup',4,True),('braided',1,True),('multi_conductor',6,False))}

def make_phase6_demo():
    from .phase5 import make_phase5_demo
    from .model import catalog
    project=make_phase5_demo();project.name='Phase 6 component engineering'
    for i,key in enumerate([*new_products(),"pickup.seymour_duncan.prails.bridge.standard"]):project.add(key,catalog()[key],i*100,320)
    wire=next(iter(project.wires.values()))
    wire.custom_conductor_mm=.5;wire.insulation_material='PVC';wire.display_thickness_mm=1.8
    wire.label='Independent pickup lead';wire.label_visible=True
    project.create_cable(cable_catalog()['hookup'],[wire.id])
    return project


def prails_product(definitions):
    from .engineering import PolePiece, MagneticConstruction
    old=definitions['pickup.seymour_duncan.sh4.bridge.4c.uncovered']
    d=old.model_copy(deep=True);key='pickup.seymour_duncan.prails.bridge.standard'
    d.definition_id=key;d.name='Seymour Duncan P-Rails 6-string bridge standard';d.revision=1
    d.physical_package.id='package.'+key;d.physical_package.verification='provisional'
    d.physical_package.dimensions=(69,36.5252,23.0378)
    d.electrical_specification.id='electrical.'+key
    d.properties={'coil_count':2,'active':False,'magnetic_polarity':'unknown','winding_direction':'unknown','dc_resistance_ohms':18900}
    d.electrical_specification.values=d.properties.copy()
    source=EvidenceSource(id='sd_prails',title='P-Rails manufacturer product page',url='https://www.seymourduncan.com/single-product/p-rails')
    drawing=EvidenceSource(id='sd_prails_drawing',title='6-string P-Rails humbucker dimensional drawing',url='https://www.seymourduncan.com/images/dimensions/HB-6-String-P-Rails.jpg')
    e=d.engineering;e.model='P-Rails';e.part_number='P-Rails / 6-string / bridge / standard';e.product_variant='Standard spacing; SKU/color unspecified'
    e.sources={source.id:source,drawing.id:drawing};e.properties={}
    for name,value in [('construction','humbucker'),('coil_count',2),('active',False),('dc_resistance_ohms',18900)]:e.properties[name]=fact(value,source.id,'Tech specs / product details')
    for name,value in [('mounting_centers_mm',77.47),('pole_row_separation_mm',12.7),('blade_length_mm',57.658),('screw_outer_span_mm',48.895),('body_height_mm',16.6878)]:e.properties[name]=fact(value,drawing.id,'Drawing callouts in inches converted by 25.4','dimensions')
    e.properties['pole_style']=fact('mixed_blade_screw',drawing.id,'Plan view','pole_construction')
    for name in ('dimensions_mm','terminal_positions_mm','terminal_roles','coil_terminals','conductor_mapping','pole_geometry','body_geometry','mounting_geometry','physical_parts'):
        e.properties[name]=PropertyEvidence(status='PROVISIONAL',note='Functional/visual abstraction; detailed model-specific dimensions or coil-to-color correspondence unresolved')
    for name in ('magnetic_polarity','winding_direction','phase_convention','inductance_h'):e.properties[name]=PropertyEvidence()
    e.properties['magnet_type']=fact('Alnico 5',source.id,'Tech specs','magnetic_polarity')
    e.properties['magnet_configuration']=fact('Pair of bar magnets',source.id,'Product details','magnetic_polarity')
    pickup=e.pickup;pickup.pole_style='mixed_blade_screw';pickup.magnetic=MagneticConstruction(magnet_type='Alnico 5',configuration='Pair of bar magnets')
    pickup.poles=[PolePiece(style='blade',position=(0,-6.35,16.6878),dimensions=(57.658,2,1))]
    pickup.poles += [PolePiece(style='slotted_screw',position=((i-2.5)*9.779,6.35,16.6878),dimensions=(4,4,1)) for i in range(6)]
    pickup.mounting_points=[(-38.735,0,1),(38.735,0,1)]
    pickup.physical_parts=[PhysicalPart(id='bobbin_'+str(i),kind='bobbin',position=(0,y,8.3439),dimensions=(69,17,16.6878)) for i,y in enumerate((-9,9))]
    pickup.physical_parts += [PhysicalPart(id='tab_'+str(i),kind='mounting_tab',position=(x*38,0,.5),dimensions=(10,6,1),color='#adbfc9') for i,x in enumerate((-1,1))]
    for conductor in pickup.conductors:
        conductor.color_hex=None;conductor.color_name='Unknown model-specific coil/color correspondence';conductor.evidence_property='conductor_mapping'
    e.limitations=['Exact SKU/color not selected; variant identified by manufacturer model, position and spacing.',
        'A/B functional coil ends do not identify which physical coil is P90 or rail. Color assignments are deliberately unknown.',
        'Body length, screw diameters, tab outline, cable exit, absolute polarity and winding direction unresolved.']
    d.manufacturer_product=ManufacturerProduct(id='product.'+key,manufacturer_id=e.manufacturer_id,part_number=e.part_number,definition_id=key,package_id=d.physical_package.id,electrical_specification_id=d.electrical_specification.id)
    return {key:Definition.model_validate(d.model_dump())}

