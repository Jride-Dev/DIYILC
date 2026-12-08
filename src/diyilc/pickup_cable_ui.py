"""Nonmodal conductor placement on the existing wire/cable architecture."""
from PySide6.QtWidgets import QMenu,QPushButton,QLabel,QComboBox,QWidget,QHBoxLayout
from .model import Terminal
from .pickup_cables import pickup_pins,create_pickup_cable,cable_warnings

class PickupCableTools:
 def pickup_context(self,key,position):
  if key not in self.project.components:return
  if not pickup_pins(self.project.definition_for(self.project.components[key])):return
  menu=QMenu(self);menu.setObjectName('pickup.context')
  action=menu.addAction('Create Pickup Cable');action.setObjectName('pickup.create_cable');action.triggered.connect(lambda:self.create_selected_pickup_cable(key));menu.exec(position)

 def create_selected_pickup_cable(self,key):
  existing=next((c for c in self.project.cables.values() if c.pickup_component_id==key or c.kind=='four_conductor_pickup' and len(c.conductor_wire_ids)==4 and all(self.project.wires[k].source and self.project.wires[k].source.component_id==key for k in c.conductor_wire_ids)),None)
  if existing:self.set_tool('select');self.select(existing.id);return
  self.set_tool('select');candidate=self.project.model_copy(deep=True);cable=create_pickup_cable(candidate,key)
  self.snapshot();self.project=candidate;self.selection=cable.id;self.refresh()

 def begin_conductor(self,key,end='destination'):
  self.set_tool('wire');self.pending_cable_item=None;self.routing_conductor=(key,end)
  wire=self.project.wires[key];cable=next(c for c in self.project.cables.values() if key in c.conductors.values())
  self.selection=cable.id;self.pending=wire.source if end=='destination' else wire.destination
  bundle=self.project.conductor_bundle_path(cable,wire);self.routing_origin=bundle[-1] if end=='destination' else bundle[0]
  self.route_controls=list(getattr(wire,end+'_breakout_controls'));self.refresh()

 def commit_conductor(self,terminal):
  key,end=self.routing_conductor;wire=self.project.wires[key]
  other=wire.source if end=='destination' else wire.destination
  if terminal==other:self.statusBar().showMessage('Choose a different terminal; this would connect the same endpoint');return
  self.project.endpoint(terminal);self.snapshot();self.project.reassign_endpoint(key,end,terminal)
  setattr(wire,end+'_breakout_controls',list(self.route_controls))
  if end=='source':
   for cable in self.project.cables.values():
    if key in cable.conductors.values():cable.mapping_status[key]='manual'
  self.set_tool('select')

 def disconnect_conductor(self,key,end='destination'):
  wire=self.project.wires[key];point=self.project.wire_endpoint(wire,end);self.snapshot()
  setattr(wire,end+'_free',point);setattr(wire,end,None);self.set_tool('select')

 def edit_conductor(self,key):
  self.set_tool('select');self.select(key)

 def move_breakout(self,key):
  if self.project.cables[key].routing_reference_component:
   self.statusBar().showMessage('Body-relative cable: edit local Jacket end coordinates below');return
  self.set_tool('wire');self.routing_breakout=key;self.selection=key;self.routing_origin=self.project.cable_path(self.project.cables[key])[-1];self.refresh()

 def inspect_pickup_cable(self,cable):
  from .cable_ui import route_text,parse_points
  name=QLabel(cable.name);name.setWordWrap(True);self.properties.addRow(name)
  specification=QLabel('Cable dimensions are generic editable values. Mapping status below applies only to the conductor color/terminal assignment.');specification.setWordWrap(True);self.properties.addRow(specification)
  help=QLabel('Choose a conductor, move without holding a button, click bends and then a destination terminal. Escape cancels. Each end connects only on a terminal click.');help.setWordWrap(True);self.properties.addRow(help)
  intent=QComboBox();intent.setObjectName('cable.intent');intent.addItems(['custom','series','split','parallel','phase_reversal']);intent.setCurrentText(cable.wiring_intent);intent.currentTextChanged.connect(lambda value:self.set_cable_intent(cable.id,value));self.properties.addRow('Wiring intent',intent)
  for identity,key in cable.conductors.items():
   wire=self.project.wires[key];active=getattr(self,'routing_conductor',None)==(key,'destination')
   label=QLabel(('ACTIVE · ' if active else '')+cable.conductor_labels.get(key,cable.conductor_labels.get(identity,wire.label or identity))+' · ID '+identity[-8:]+(' · SHIELD' if key==cable.shield_wire_id else ''))
   label.setWordWrap(True);label.setStyleSheet('border-left: 5px solid '+wire.color+'; padding-left: 5px;');label.setToolTip('Conductor ID: '+identity+'\nWire ID: '+key);self.properties.addRow(label)
   def end_text(end):
    t=getattr(wire,end)
    if not t:return 'Unconnected'
    owner=self.project.components[t.component_id];return owner.name[:22]+' / '+t.terminal_id
   info=QLabel('Source: '+end_text('source')+'\nDestination: '+end_text('destination')+'\nStatus: '+('Connected' if wire.source and wire.destination else 'Unconnected end')+'\nMapping: '+cable.mapping_status.get(key,'existing explicit assignment'));info.setWordWrap(True);info.setObjectName('cable.status.'+key);self.properties.addRow(info)
   row=QWidget();buttons=QHBoxLayout(row);buttons.setContentsMargins(0,0,0,0)
   for title,role,callback in [('Route / reroute','route',lambda checked=False,k=key:self.begin_conductor(k)),('Disconnect','disconnect',lambda checked=False,k=key:self.disconnect_conductor(k)),('Details','details',lambda checked=False,k=key:self.edit_conductor(k))]:
    button=QPushButton(title);button.setObjectName('cable.'+role+'.'+key);button.clicked.connect(callback);buttons.addWidget(button)
   self.properties.addRow(row)
   if wire.source is None:self.endpoint_control(wire,'Assign pickup source',None,'source')
  button=QPushButton('Move breakout · click new position');button.setObjectName('cable.move_breakout');button.clicked.connect(lambda:self.move_breakout(cable.id));self.properties.addRow(button)
  for name in ('jacket_start','jacket_end'):
   point=self.project.cable_path(cable)[0] if name=='jacket_start' and cable.pickup_exit_local is not None else getattr(cable,name)
   self.edit(name.replace('_',' ').title(),route_text([point]) if point else '',lambda text,n=name:self.set_cable_point(cable.id,n,text))
  if cable.pickup_exit_local is not None:
   follows=QLabel('Pickup end follows the pickup. Editing Jacket start makes that point fixed. Destination breakout stays in world coordinates.');follows.setWordWrap(True);self.properties.addRow(follows)
  self.edit('Cable bends x,y,z',route_text(cable.controls),lambda text:setattr(self.project.cables[cable.id],'controls',parse_points(text)))
  self.edit('Jacket diameter (mm)',cable.jacket_diameter_mm or '',lambda text:setattr(self.project.cables[cable.id],'jacket_diameter_mm',float(text)))
  self.edit('Jacket material',cable.jacket_material,lambda text:setattr(self.project.cables[cable.id],'jacket_material',text))
  self.edit('Body-relative routing component ID',cable.routing_reference_component or '',lambda text:setattr(self.project.cables[cable.id],'routing_reference_component',text or None))
  for warning in cable_warnings(self.project,cable):
   text=QLabel(warning);text.setWordWrap(True);text.setStyleSheet('color: #e7be79');self.properties.addRow(text)

 def set_cable_intent(self,key,value):
  self.snapshot();self.project.cables[key].wiring_intent=value;self.refresh()
