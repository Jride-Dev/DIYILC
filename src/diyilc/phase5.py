"""Curated Phase 5 catalog and conservative generic engineering templates."""
import json
from importlib.resources import files
from .engineering import EngineeringData, PropertyEvidence, PickupEngineering, Coil
from .model import Definition, PhysicalPackage, ElectricalSpecification, ManufacturerProduct
from .phase4 import pot_package


def product_catalog():
    payload=json.loads(files('diyilc').joinpath('phase5_products.json').read_text(encoding='utf-8'))
    result={}
    for record in payload['products']:
        record=dict(record)
        engineering=record['engineering']
        engineering['sources']={key:payload['sources'][key] for key in engineering.pop('source_ids')}
        definition=Definition.model_validate(record)
        key=definition.definition_id
        if key in result: raise ValueError(f'Duplicate catalog ID {key}')
        result[key]=definition
    return result


def template(key,name,shape,category,dimensions,terminals,properties,*,states=None,engineering=None,variant=''):
    roles={t:t for t in terminals}
    package=PhysicalPackage(id='package.'+key,dimensions=dimensions,terminals=terminals)
    electrical=ElectricalSpecification(id='electrical.'+key,values=properties.copy(),terminal_roles=roles,contact_matrix=states or [])
    data=engineering or EngineeringData(properties={
        'dimensions_mm':PropertyEvidence(value=list(dimensions),status='PROVISIONAL'),
        'terminal_positions_mm':PropertyEvidence(value={t:list(p) for t,p in terminals.items()},status='PROVISIONAL'),
        'terminal_roles':PropertyEvidence(value=roles,status='PROVISIONAL')})
    return Definition(definition_id=key,type_id={'pot':'potentiometer','cap':'capacitor','jack':'output_jack','junction':'ground_terminal'}.get(shape,shape),
        name=name,category=category,shape=shape,dimensions=dimensions,terminals=terminals,properties=properties,
        physical_package=package,electrical_specification=electrical,engineering=data,
        color={'cap':'#8c7150','resistor':'#ab885a','pot':'#9b9c91','jack':'#80858d','switch':'#486458','junction':'#b4bdc5'}.get(shape,'#394454'),
        variant=variant,dimension_source='Generic/custom engineering template: mechanical geometry provisional')


def generic_pots():
    result={}
    for kind in ('no_load','blend','dual_gang','concentric','push_pull','push_push'):
        key='pot.generic.'+kind
        base=pot_package(24);terminals=dict(base.terminals)
        sections=[['lug_1','wiper','lug_3']]
        if kind in ('blend','dual_gang','concentric'):
            for t,(x,y,z) in list(terminals.items()):
                if t!='case_ground':terminals['gang_b_'+t]=(x,y+7,z)
            sections.append(['gang_b_lug_1','gang_b_wiper','gang_b_lug_3'])
        states=[]
        if kind in ('push_pull','push_push'):
            for pole,x in (('a',-4),('b',4)):
                for index,role in enumerate(('throw_1','common','throw_2')):
                    terminals[f'switch_{pole}_{role}']=(x,-8+index*4, -5)
            states=[[(f'switch_{pole}_common',f'switch_{pole}_throw_{n}') for pole in ('a','b')] for n in (1,2)]
        properties={'resistance_ohms':500000,'taper':'audio','pot_type':kind,'no_load':kind=='no_load','at_no_load_stop':False}
        if kind in ('blend','dual_gang','concentric'):
            properties['gang_b_resistance_ohms']=500000
            properties['gang_b_taper']='custom' if kind=='blend' else 'audio'
        if kind=='blend':properties['taper']='custom'
        if states:properties['position']=1
        definition=template(key,kind.replace('_',' ').title()+' pot (generic/provisional)','pot','Potentiometers/Generic / Custom',(24,24,10),terminals,properties,states=states)
        definition.engineering.properties['sections']=PropertyEvidence(value=sections,status='PROVISIONAL')
        if states:
            definition.engineering.properties['contact_matrix']=PropertyEvidence(value=json.loads(json.dumps(states)),status='PROVISIONAL',note='Abstract DPDT positions, not manufacturer lug/actuator mapping')
        result[key]=definition
    return result


def generic_passives():
    result={}
    for kind in ('ceramic_disc','polyester_film','polypropylene_film','axial_film','radial_film','paper_in_oil_style','electrolytic'):
        polarized=kind=='electrolytic'
        terminals={'positive':(-5,6,1),'negative':(5,6,1)} if polarized else {'a':(-5,6,1),'b':(5,6,1)}
        key='capacitor.generic.'+kind
        result[key]=template(key,kind.replace('_',' ').title()+' capacitor','cap','Capacitors/'+('Electrolytic' if polarized else 'Ceramic' if kind=='ceramic_disc' else 'Film'),(12,7,10),terminals,
            {'capacitance_farads':47e-9,'voltage_rating':0,'tolerance_percent':0,'dielectric':kind,'polarity':'polarized' if polarized else 'nonpolar'},variant='electrolytic' if polarized else 'ceramic' if kind=='ceramic_disc' else kind)
        result[key].engineering.properties['voltage_rating']=PropertyEvidence(note='Unknown; zero is legacy unspecified sentinel, not a rated voltage')
        result[key].engineering.properties['polarity']=PropertyEvidence(value='polarized' if polarized else 'nonpolar',status='PROVISIONAL')
    for kind in ('carbon_composition','carbon_film','metal_film','metal_oxide','wirewound','smd'):
        key='resistor.generic.'+kind
        size=(3.2,1.6,.6) if kind=='smd' else (9,4,4)
        result[key]=template(key,kind.replace('_',' ').title()+' resistor','resistor','Resistors/'+kind.replace('_',' ').title(),size,{'a':(-size[0]/2-2,0,1),'b':(size[0]/2+2,0,1)},
            {'resistance_ohms':4700,'tolerance_percent':1,'power_watts':0,'band_count':5 if kind=='metal_film' else 4,'temperature_coefficient_ppm':0,'resistor_type':kind},variant=kind)
    return result


def generic_switches_and_grounds():
    result={}
    designs={
        'spst_on_off':({'common':(-4,7,2),'throw':(4,7,2)},[[],[('common','throw')]]),
        'spdt_on_on':({'common':(0,7,2),'throw_1':(-5,7,2),'throw_2':(5,7,2)},[[('common','throw_1')],[('common','throw_2')]]),
        'momentary_no':({'common':(-4,7,2),'throw':(4,7,2)},[[],[('common','throw')]]),
        'kill_switch_nc':({'common':(-4,7,2),'throw':(4,7,2)},[[('common','throw')],[]]),
        'rotary_1pole_6way':({'common':(0,0,2),**{f'throw_{i}':((i-3.5)*4,10,2) for i in range(1,7)}},[[('common',f'throw_{i}')] for i in range(1,7)])}
    for kind,(terminals,states) in designs.items():
        key='switch.generic.'+kind
        result[key]=template(key,kind.replace('_',' ').upper()+' (generic)','switch','Switches/'+('Rotary' if kind.startswith('rotary') else 'Specialty' if 'momentary' in kind or 'kill' in kind else 'Toggle'),(16,12,12),terminals,{'position':1},states=states)
    # ON-ON-ON is deliberately two distinct pole sequences, not one ambiguous generic matrix.
    terms={f'{pole}_{role}':(x, y,2) for pole,x in (('a',-4),('b',4)) for role,y in (('1',-5),('common',0),('2',5))}
    dpdt_key='switch.generic.dpdt_on_on'
    result[dpdt_key]=template(dpdt_key,'DPDT ON-ON (generic/provisional)','switch','Switches/Mini Toggle',(16,12,12),terms,{'position':1},states=[[('a_common','a_1'),('b_common','b_1')],[('a_common','a_2'),('b_common','b_2')]])
    for variant,middle in (('a',[('a_common','a_1'),('b_common','b_2')]),('b',[('a_common','a_2'),('b_common','b_1')])):
        key='switch.generic.dpdt_on_on_on.'+variant
        result[key]=template(key,'DPDT ON-ON-ON sequence '+variant.upper()+' (provisional)','switch','Switches/Mini Toggle',(16,12,12),terms,{'position':1},states=[[('a_common','a_1'),('b_common','b_1')],middle,[('a_common','a_2'),('b_common','b_2')]])
    for domain in ('signal_ground','chassis_ground','protective_earth','pickup_shield','cover_ground','case_ground','solder_lug','solder_junction'):
        key='ground.'+domain
        result[key]=template(key,domain.replace('_',' ').title(),'junction','Grounding/'+('Junctions' if 'solder' in domain else domain.replace('_',' ').title()),(6,6,2),{'connection':(0,0,1)},{'ground_domain':domain},variant='ground-symbol' if 'ground' in domain or domain=='protective_earth' else '')
    return result


def extend_catalog(definitions):
    # Existing definitions keep their IDs and verified contacts; metadata categories may evolve.
    for definition in definitions.values():
        if definition.shape in ('pickup','pot','cap','resistor') and '/' not in definition.category:
            definition.category += '/Generic / Custom'
    additions={**generic_pots(),**generic_passives(),**generic_switches_and_grounds(),**product_catalog()}
    if definitions.keys() & additions.keys():raise ValueError('Phase 5 catalog ID collision')
    definitions.update(additions)
    return definitions


def make_phase5_demo():
    from .model import Project, Wire, Terminal, NamedNet, catalog
    definitions=catalog()
    project=Project(name="Phase 5 engineering and wire styles",
        description="Engineering comparison, not a bench-verified circuit. Inspect each property's sources and limitations before hardware wiring.")
    keys=['pickup.seymour_duncan.sh4.bridge.4c.uncovered','pickup.dimarzio.dp100.standard',
          'pickup.dimarzio.dp100.f_spaced','pickup.dimarzio.dp102','pickup.seymour_duncan.shr1.bridge',
          'pickup.seymour_duncan.spb1','pickup.emg.81.solderless','output_jack.neutrik.nmj6hcd2',
          'potentiometer.bourns.pdb183_gtr01_504a2','capacitor.generic.electrolytic',
          'resistor.generic.metal_film','pot.generic.dual_gang']
    parts=[]
    for index,key in enumerate(keys):
        part=project.add(key,definitions[key],(index%4)*145,(index//4)*100)
        part.name=definitions[key].engineering.model if definitions[key].engineering.model else definitions[key].name
        parts.append(part)
    destination=parts[8]
    for index,source in enumerate(parts[:4]):
        wire=Wire(source=Terminal(component_id=source.id,terminal_id='coil_a_start'),
            destination=Terminal(component_id=destination.id,terminal_id='wiper'),
            controls=[(source.position[0],source.position[1]+45,5),(destination.position[0]-25,destination.position[1]+35,5)],
            color=('#202020','#df3030','#346eb1','#29a560')[index],stripe_type=('none','longitudinal','spiral','spiral')[index],
            stripe_color='#ffffff',diagram_style=('solid','solid','dashed','dotted')[index],construction='stranded')
        project.wires[wire.id]=wire
    for owner,terminal_id in ((parts[0],'shield'),(destination,'case_ground')):
        net=NamedNet(name='SIGNAL_GND',domain='signal_ground',terminals=[Terminal(component_id=owner.id,terminal_id=terminal_id)])
        project.named_nets[net.id]=net
    return project
