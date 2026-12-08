"""Physical wire/cable presets. Generic external dimensions are explicit design defaults."""
from dataclasses import dataclass,field
from functools import lru_cache
from .model import CableDefinition,Wire

NIST='https://nvlpubs.nist.gov/nistpubs/Legacy/circ/nbscircular31.pdf'
BELDEN='https://www.belden.com/products/cable/electronic-wire-cable/lead-wire-hook-up-wire/8524'
GAVITT='https://www.stewmac.com/electronics/components-and-parts/wires/vintage-stranded-core-push-back-wire---50-feet/'
COLORS={'Black':'#25282b','White':'#eeeeea','Yellow':'#edca43','Red':'#c94643','Green':'#498f57','Blue':'#487bc2'}

@dataclass
class LibraryWire:
 id:str
 name:str
 category:str
 specs:list[dict]=field(default_factory=list)
 cable:CableDefinition|None=None
 manufacturer:str|None=None
 source_url:str=''
 verification:str='PROVISIONAL_GENERIC'
 notes:str='Generic editable external dimensions; no manufacturer thickness or strand-count claim.'
 terminal_roles:list[str]=field(default_factory=list)

 @property
 def shielded(self):return bool(self.cable and self.cable.shielded)

def nominal_diameter(awg):return .127*92**((36-awg)/39)

@lru_cache(maxsize=1)
def wire_library():
 result={}
 def add(key,name,category,specs,cable=None,**metadata):
  result[key]=LibraryWire(key,name,category,specs,cable,**metadata)
 for color,hexcolor in list(COLORS.items())[:5]:
  spec=dict(awg=22,insulation_mm=1.8,insulation_material='cloth',construction='stranded',material='tinned copper',color=hexcolor,stripped_start_mm=3,stripped_end_mm=3)
  add('wire.generic.cloth.'+color.lower(),'22 AWG cloth push-back / '+color,'Cloth Push-Back',[spec])
  spec={**spec,'insulation_mm':1.778,'insulation_source':GAVITT}
  add('wire.gavitt.cloth.'+color.lower(),'Gavitt 22 AWG stranded cloth / '+color,'Cloth Push-Back',[spec],manufacturer='Gavitt (StewMac listing)',source_url=GAVITT,verification='VERIFIED_SECONDARY_FIELDS',notes='Listing documents 22 AWG, tinned stranded, celanese/waxed cotton, nominal 0.070 inch overall diameter and listed colors. Strand count and fabric thickness unknown.')
 for awg in (18,20,22,24,26,28):
  for construction in ('solid','stranded'):
   add(f'wire.generic.pvc.{awg}.{construction}',f'PVC {awg} AWG / {construction}','PVC Hookup',[dict(awg=awg,insulation_mm=max(1.4,nominal_diameter(awg)+.6),insulation_material='PVC',construction=construction,color='#c94643',material='copper')])
 for awg in (18,22,26):
  add(f'wire.generic.silicone.{awg}',f'Silicone {awg} AWG','Silicone',[dict(awg=awg,insulation_mm=max(1.6,nominal_diameter(awg)+.8),insulation_material='silicone',construction='stranded',color='#487bc2',material='tinned copper')])
 for material in ('copper','tinned copper'):
  for construction in ('solid','stranded'):
   add('wire.generic.bare.'+material.replace(' ','_')+'.'+construction,'Bare '+material+' / '+construction,'Bare Conductors',[dict(awg=22,insulation_mm=nominal_diameter(22),insulation_material='none',construction=construction,material=material,color='#c48354')])
 add('wire.belden.8524','Belden 8524 / 22 AWG 7x30 / black','PVC Hookup',[dict(awg=22,strand_count=7,construction='stranded',material='tinned copper',insulation_material='PVC',insulation_mm=.064*25.4,insulation_wall_mm=.017*25.4,color=COLORS['Black'],minimum_bend_radius_mm=16,insulation_source=BELDEN)],manufacturer='Belden',source_url=BELDEN,verification='VERIFIED_MANUFACTURER_FIELDS',notes='8524: 22 AWG 7x30 tinned copper; PVC OD 0.064 inch, nominal wall 0.017 inch; minimum bend radius 16 mm. AWG diameter is area-equivalent, not measured stranded-bundle envelope.')
 groups=[('braided','Braided Shield',1,True,'none'),('coaxial','Single-Conductor Shielded',1,True,'PVC'),('shielded_single','Single-Conductor Shielded',1,True,'PVC'),('two_conductor_shielded','Dual-Conductor Shielded',2,True,'PVC'),('two_unshielded','Dual-Conductor Unshielded',2,False,'PVC'),('four_conductor_pickup','Four-Conductor Pickup Cable',4,True,'PVC'),('multi_conductor','Multi-Conductor Cable',6,False,'PVC'),('custom','Custom Cable',4,False,'PVC')]
 for key,category,count,shield,jacket in groups:
  kind=key if key not in ('two_unshielded','custom') else 'multi_conductor'
  d=CableDefinition(id='cable.physical.generic.'+key,name='Generic '+category,kind=kind,conductor_count=count,shielded=shield,jacket_diameter_mm=3.5 if count<3 else 5,insulation_material='PVC',jacket_material=jacket)
  specs=[dict(awg=24,insulation_mm=1.2,insulation_material='PVC',construction='stranded',material='tinned copper',color=list(COLORS.values())[i%len(COLORS)],stripped_start_mm=3,stripped_end_mm=3) for i in range(count)]
  add(d.id,d.name,category,specs,d,notes='Generic cable; colors are per-conductor choices, not universal manufacturer pickup color assignments. Shield remains a separate electrical conductor.')
 sd_url='https://www.seymourduncan.com/images/wiring-diagrams/WD_Pickup_Color_Codes.pdf'
 d=CableDefinition(id='cable.generic.sd_sh4_colors',name='Generic 4-core / SH-4 color convention',kind='four_conductor_pickup',conductor_count=4,shielded=True,jacket_diameter_mm=5,source_url=sd_url)
 specs=[dict(awg=24,insulation_mm=1.2,insulation_material='PVC',construction='stranded',material='tinned copper',color=color,stripped_start_mm=3,stripped_end_mm=3) for color in ('#171717','#ffffff','#279b49','#df3030')]
 add(d.id,d.name,'Four-Conductor Pickup Cable',specs,d,manufacturer='Seymour Duncan (color map only)',source_url=sd_url,verification='VERIFIED_ELECTRICAL_COLORS_ONLY; PROVISIONAL_PHYSICAL',notes='Color convention scoped to the existing SH-4 four-conductor definition: black coil A start, white A finish, green B start, red B finish; separate bare shield. Gauge, dimensions, jacket and stranding are generic editable placeholders, not verified SH-4 cable specifications.',terminal_roles=['coil_a_start','coil_a_finish','coil_b_start','coil_b_finish','shield'])
 return result

def add_assembly(project,item,terminations,start=None,end=None,controls=()):
 """One transactional caller owns undo; each termination pairs source/destination for one conductor."""
 count=len(item.specs)+int(item.shielded)+(item.cable.subshield_count if item.cable else 0)
 if len(terminations)!=count:raise ValueError('Assign every conductor and shield independently')
 wires=[]
 for i,(source,destination) in enumerate(terminations):
  spec=item.specs[i].copy() if i<len(item.specs) else dict(awg=24,insulation_mm=nominal_diameter(24),insulation_material='none',material='tinned copper',construction='stranded',color='#bbc3c9',electrical_function='shield')
  wire=Wire(source=source,destination=destination,library_id=item.id,**spec);project.wires[wire.id]=wire;wires.append(wire)
 if not item.cable:return wires[0]
 signals=len(item.specs)
 cable=project.create_cable(item.cable,[w.id for w in wires[:signals]],wires[signals].id if item.shielded else None,subshield_wire_ids=[w.id for w in wires[signals+int(item.shielded):]])
 a=project.endpoint(wires[0].source);b=project.endpoint(wires[0].destination)
 cable.jacket_start=start or tuple(x+(y-x)*.2 for x,y in zip(a,b));cable.jacket_end=end or tuple(x+(y-x)*.8 for x,y in zip(a,b));cable.controls=list(controls);cable.jacket_material=item.cable.jacket_material
 project.check_references();return cable
