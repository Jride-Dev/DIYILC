"""Instrument-electronics interaction acceptance example; no new production model count."""
from .model import Project,catalog,Terminal,Wire,PassiveLead
from .wire_library import wire_library,add_assembly

def make_phase81_demo():
 p=Project(name='Phase 8.1 placement and physical wiring');defs=catalog();parts=[]
 keys=['strat','production.pickup.traditional_49','production.potentiometer.24_split','production.potentiometer.24_split','production.switch.blade5_open','production.capacitor.disc_12','production.resistor.axial_metal_0p25','production.jack.open_ts']
 positions=[(0,0),(100,0),(0,90),(70,90),(145,90),(20,130),(85,130),(150,150)]
 for key,(x,y),name in zip(keys,positions,('Single coil','Humbucker','Volume','Tone','Selector','Tone capacitor','Resistor','Output')):
  part=p.add(key,defs[key],x,y);part.name=name;parts.append(part)
 def t(i,pin):return Terminal(component_id=parts[i].id,terminal_id=pin)
 cloth=wire_library()['wire.generic.cloth.yellow']
 wire=add_assembly(p,cloth,[(t(2,'lug_1'),t(3,'wiper'))]);wire.controls=[(20,70,15),(55,70,15)]
 item=wire_library()['cable.physical.generic.four_conductor_pickup']
 pairs=[(t(1,pin),t(4,target)) for pin,target in zip(('coil_a_start','coil_a_finish','coil_b_start','coil_b_finish','shield'),('pole_a_common','pole_a_throw_1','pole_a_throw_2','pole_a_throw_3','pole_b_common'))]
 cable=add_assembly(p,item,pairs,start=(120,28,8),end=(125,65,8),controls=[(135,45,12)])
 for index,wire_id in enumerate(cable.conductor_wire_ids):
  p.wires[wire_id].source_breakout_controls=[(95+index*4,20,8)]
  p.wires[wire_id].destination_breakout_controls=[(125+index*5,75,8)]
 for index,pair in ((5,[(2,'wiper'),(2,'case_ground')]),(6,[(3,'wiper'),(4,'pole_b_throw_1')])):
  part=parts[index]
  for pin,(owner,target) in zip(p.definition_for(part).terminals,pair):part.passive_leads[pin]=PassiveLead(attachment=t(owner,target))
  p.position_body_along_span(part.id,.35);part.position=(*part.position[:2],18)
 p.check_references();return p
