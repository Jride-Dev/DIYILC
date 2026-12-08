"""Twelve detailed visuals; prior project/catalog identities and electrical templates remain intact."""
import json
from functools import lru_cache
from importlib.resources import files

@lru_cache(maxsize=1)
def registry():
 path=files('diyilc').joinpath('assets/production/phase82_registry.json')
 return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {'assets':[]}

def extend_catalog(definitions):
 from .model import Definition,ManufacturerProduct
 from .engineering import EngineeringData,EvidenceSource,PropertyEvidence,PhysicalPart,PolePiece
 for item in registry()['assets']:
  base=definitions[item['base']];d=base.model_copy(deep=True);key='production82.'+item['id']
  d.definition_id=key;d.name=item['name'];d.revision=1;d.visual_asset_id=item['id']
  category=item['id'].split('.')[0];d.category={'potentiometer':'Potentiometers','capacitor':'Capacitors','resistor':'Resistors','pickup':'Pickups','switch':'Switches','jack':'Output Jacks'}[category]+'/Phase 8.2 detailed/'+('Manufacturer / partial geometry' if item.get('manufacturer') else 'Generic construction')
  dims=tuple(item['body_dimensions_mm']);pins={p:tuple(v) for p,v in item['terminals'].items()};d.dimensions=dims;d.terminals=pins
  d.physical_package.id='package.'+key;d.physical_package.dimensions=dims;d.physical_package.terminals=pins;d.physical_package.revision=1;d.physical_package.verification='provisional'
  d.physical_package.model_reference=item['file'];d.physical_package.orientation='Millimeters; XY body center, base z=0; -Y forward; intrinsic X/Y/Z rotations; exact anchors in package snapshot'
  d.physical_package.mechanical.update(marking_style=item['marking_style'],terminal_width_mm=3.6,terminal_depth_mm=.7,terminal_height_mm=4)
  if category=='potentiometer':
   m=d.physical_package.mechanical;d.variant='phase82_pot'
   m.update(housing_diameter_mm=dims[0],housing_depth_mm=dims[2],shaft_diameter_mm=item['shaft_diameter'],shaft_length_mm=item['shaft_total']-item['bushing'],bushing_length_mm=item['bushing'],bushing_diameter_mm=7 if 'alpha' in item['id'] else 9.525,shaft_type='solid' if item['shaft']=='plain' else 'split',shaft_surface='smooth' if item['shaft']=='plain' else 'knurled',mounting_standard='metric' if 'alpha' in item['id'] else 'imperial')
   for name in ('shaft_diameter_mm','shaft_length_mm','bushing_length_mm','bushing_diameter_mm','shaft_type','shaft_surface'):
    m['cad_reference_'+name.removesuffix('_mm')]=m[name]
  for pin,point in pins.items():
   for axis,value in zip('xyz',point):d.physical_package.mechanical['cad_anchor_'+pin+'_'+axis]=value
  if item['id'].startswith('switch.'):
   d.physical_package.mechanical.update(lever_pivot_z_mm=24,lever_step_degrees=15)
  d.electrical_specification.id='electrical.'+key
  if item.get('values'):
   d.properties.update(item['values']);d.electrical_specification.values.update(item['values'])
  d.dimension_source='Phase 8.2 original CAD; field-scoped manufacturer dimensions where documented; fine construction and unspecified coordinates remain provisional'
  e=d.engineering or EngineeringData();d.engineering=e
  source=EvidenceSource(id='phase82_primary',title='Phase 8.2 selected construction reference',url=item['source_url'],revision='Reviewed 2026-12-04')
  e.sources[source.id]=source
  for prop,value in item['verified_dimensions'].items():e.properties[prop]=PropertyEvidence(value=value,status='VERIFIED_MANUFACTURER',sources=[source.id],category='dimensions',note='Selected drawing field only; this does not certify the complete model')
  for prop in ('body_geometry','visible_appearance','terminal_positions_mm','mounting_geometry','dimensions_mm','physical_parts'):
   e.properties[prop]=PropertyEvidence(status='PROVISIONAL',note='Original detailed CAD; uncalled small construction details remain provisional')
  e.limitations=list(item['provisional'])+[item.get('provisional_variant','No whole-component or finish-chemistry verification claim')]
  if item.get('manufacturer'):
   e.manufacturer_id='manufacturer.'+item['manufacturer'].lower().replace(' ','_');e.part_number=item['part_number'];e.model=item['name'];e.product_variant='Exact selected identity; field-level evidence, provisional fine geometry'
   d.manufacturer_product=ManufacturerProduct(id='product.'+key,manufacturer_id=e.manufacturer_id,part_number=item['part_number'],definition_id=key,package_id=d.physical_package.id,electrical_specification_id=d.electrical_specification.id)
  else:
   d.manufacturer_product=None;e.manufacturer_id=None;e.part_number='';e.model=item['name']
  if category=='pickup':
   pickup=e.pickup;blade=item.get('pickup_style')=='dual_blade';rows=(-9,9);top=dims[2]-1.05 if blade else dims[2]-.8
   pickup.physical_parts=[PhysicalPart(id='bobbin'+str(i),kind='bobbin',position=(0,y,top/2),dimensions=(66.9 if blade else 66.65,16.4,top),color='#17191c') for i,y in enumerate(rows)]
   pickup.poles=[PolePiece(style='blade',position=(0,y,top),dimensions=(55.88,2.5,1)) for y in rows] if blade else [PolePiece(style='slotted_screw' if row else 'round_slug',position=((i-2.5)*9.8,y,top),dimensions=(4,4,.9)) for row,y in enumerate(rows) for i in range(6)]
   pickup.mounting_points=[(-39.37 if blade else -38.9001,0,1),(39.37 if blade else 38.9001,0,1)];pickup.cable_exit=(-dims[0]/2,dims[1]/2,8)
  definitions[key]=Definition.model_validate(d.model_dump())
 return definitions

def make_demo():
 from .model import Project,catalog,Terminal,PassiveLead,Wire
 p=Project(name='Phase 8.2 detailed twelve-component batch');defs=catalog();parts={}
 names=['Bourns 24mm','CTS 450G','Mini 16mm generic','225P 22nF','Disc 22nF','Paper tubular','Carbon comp','MRS25 47k','SH-4 JB','DP102 X2N','Oak 51993','Open TS generic']
 for i,item in enumerate(registry()['assets']):
  key='production82.'+item['id'];part=p.add(key,defs[key],(i%4)*100,(i//4)*100);part.name=names[i];parts[item['id']]=part
 # Three requested physical passive installations with fixed bodies and independent leads.
 pot=parts.get('potentiometer.bourns_pdb241_gtr02');other=parts.get('potentiometer.cts_450g_split');switch=parts.get('switch.oak51993')
 if switch:switch.position=(120,50,0)
 configs=[('capacitor.cde225p_223_400',[(pot,'wiper'),(pot,'case_ground')],.5,35),('capacitor.disc75',[(pot,'lug_1'),(other,'wiper')],.5,34),('resistor.mrs25',[(switch,'pole_a_common'),(other,'case_ground')],.4,40)]
 for asset,ends,fraction,z in configs:
  part=parts.get(asset)
  if not part or any(owner is None for owner,_ in ends):continue
  for pin,(owner,target) in zip(p.definition_for(part).terminals,ends):part.passive_leads[pin]=PassiveLead(attachment=Terminal(component_id=owner.id,terminal_id=target))
  p.position_body_along_span(part.id,fraction);part.position=(*part.position[:2],z)
  if asset=='capacitor.cde225p_223_400':part.position=(part.position[0]+13,part.position[1]+2,z)
 return p
