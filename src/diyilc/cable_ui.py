"""Wire library and independent cable termination editors for the desktop shell."""
import copy,json
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon,QPixmap,QPainter,QPen,QColor
from PySide6.QtWidgets import QTreeWidgetItem,QDialog,QFormLayout,QComboBox,QPushButton,QLabel,QLineEdit,QSpinBox,QCheckBox,QScrollArea,QWidget,QVBoxLayout,QTextBrowser,QTableWidget,QTableWidgetItem,QHeaderView
from .model import Project,Terminal,identity
from .wire_library import wire_library,add_assembly,nominal_diameter
from .pickup_cable_ui import PickupCableTools

def route_text(points):return '; '.join(','.join(f'{v:g}' for v in p) for p in points)
def parse_points(text):
 points=[tuple(float(v) for v in p.split(',')) for p in text.split(';') if p.strip()]
 if any(len(p)!=3 for p in points):raise ValueError('Use x,y,z triples separated by semicolons')
 return points

def preview_project(item):
 from .model import catalog
 p=Project();d=next(d for d in catalog().values() if d.shape=='junction');pairs=[]
 for i in range(len(item.specs)+int(item.shielded)+(item.cable.subshield_count if item.cable else 0)):
  a=p.add(d.definition_id,d,0,i*5);b=p.add(d.definition_id,d,60,i*5)
  pairs.append((Terminal(component_id=a.id,terminal_id=next(iter(d.terminals))),Terminal(component_id=b.id,terminal_id=next(iter(d.terminals)))))
 add_assembly(p,item,pairs,start=(12,0,3),end=(48,0,3))
 return p

class CableTools(PickupCableTools):
 def add_wire_items(self,categories,query):
  for item in wire_library().values():
   spec=item.specs[0]
   values={'catalog':'Manufacturer wires & cables' if item.manufacturer else 'Generic wires & cables','category':'Wires & Cables','manufacturer':item.manufacturer,'construction':spec.get('construction'),'awg':spec['awg'],'conductor_count':len(item.specs),'shielding':'Shielded' if item.shielded else 'Unshielded','insulation':spec['insulation_material'],'color':spec['color'],'verification':item.verification}
   if any(c.currentData() is not None and c.currentData()!=values.get(n) for n,c in self.library_filters.items()):continue
   text=' '.join((item.id,item.name,item.category,str(values),item.notes)).casefold()
   if not all(token in text for token in query.split()):continue
   parent=self.parts;path=''
   for segment in ('Wires & Cables','Manufacturer' if item.manufacturer else 'Generic',item.category):
    path+='/'+segment
    if path not in categories:categories[path]=QTreeWidgetItem(parent,[segment])
    parent=categories[path]
   row=QTreeWidgetItem(parent,[item.name]);row.setData(0,Qt.ItemDataRole.UserRole,item.id)
   image=QPixmap(96,26);image.fill(Qt.GlobalColor.transparent);painter=QPainter(image);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
   for i,s in enumerate(item.specs[:4]):
    painter.setPen(QPen(QColor(s['color']),max(2,min(5,s['insulation_mm']*3))));painter.drawLine(4,5+i*5,90,5+i*5)
   painter.end();row.setIcon(0,QIcon(image))

 def preview_wire(self,item):
  self.library_preview.show();self.asset_thumbnail.hide();self.asset_inspect.hide()
  self.library_preview.sync(preview_project(item),None);self.library_preview.fit()
  spec=item.specs[0]
  self.preview_caption.setText(item.name+'\n'+item.verification+f'\n{len(item.specs)} conductor(s); {spec["awg"]} AWG; {spec["insulation_material"]}; nominal insulated OD {spec["insulation_mm"]:g} mm.\n'+('Independent shield.' if item.shielded else 'Unshielded.'))
  self.wire_spec_details.show()

 def show_wire_specs(self):
  from html import escape
  row=self.parts.currentItem();key=row.data(0,Qt.ItemDataRole.UserRole) if row else None
  if key not in wire_library():return
  item=wire_library()[key];dialog=QDialog(self);dialog.setWindowTitle(item.name+' specifications');layout=QVBoxLayout(dialog);text=QTextBrowser();text.setOpenExternalLinks(True)
  body='<h2>'+escape(item.name)+'</h2><p>'+escape(item.verification)+'</p><p>'+escape(item.notes)+'</p>'
  if item.source_url:body+='<p><a href="'+escape(item.source_url)+'">Specification source</a></p>'
  body+='<pre>'+escape(json.dumps({'conductors':item.specs,'cable':item.cable.model_dump() if item.cable else None},indent=2))+'</pre>';text.setHtml(body);layout.addWidget(text);dialog.resize(720,650);dialog.exec()

 def choose_physical_wire(self,item):
  item=copy.deepcopy(item)
  if item.category in ('Custom Cable','Multi-Conductor Cable'):
   item=self.configure_cable(item)
   if item is None:return
  self.pending_cable_item=item if item.cable else None
  self.wire_defaults=({**item.specs[0],'library_id':item.id} if not item.cable else {})
  self.set_tool('wire')
  self.statusBar().showMessage(item.name+': click source, add bends, then click destination. Escape cancels.')

 def configure_cable(self,item):
  dialog=QDialog(self);dialog.setWindowTitle('Configure generic cable');form=QFormLayout(dialog)
  count=QSpinBox();count.setRange(1,64);count.setValue(len(item.specs));form.addRow('Conductor count',count)
  shield=QCheckBox();shield.setChecked(item.shielded);form.addRow('Independent shield',shield)
  subshield=QCheckBox();subshield.setChecked(bool(item.cable.subshield_count));form.addRow('Independent conductive sub-shield',subshield)
  table=QTableWidget();table.setObjectName('cable.custom.conductors');table.setColumnCount(6);table.setHorizontalHeaderLabels(['AWG','Color (hex)','Insulated OD mm','Insulation','Construction','Conductor material']);table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents);form.addRow(table)
  def resize_rows():
   previous=table.rowCount();table.setRowCount(count.value())
   for i in range(previous,count.value()):
    values=item.specs[min(i,len(item.specs)-1)]
    for column,(name,choices) in enumerate([('awg',list(range(10,41))),('color',None),('insulation_mm',None),('insulation_material',['PVC','silicone','cloth','none']),('construction',['solid','stranded','unspecified']),('material',['copper','tinned copper'])]):
     if choices:
      combo=QComboBox();combo.addItems([str(v) for v in choices]);combo.setCurrentText(str(values.get(name,choices[0])));table.setCellWidget(i,column,combo)
     else:table.setItem(i,column,QTableWidgetItem(str(values.get(name,''))))
  count.valueChanged.connect(resize_rows);resize_rows()
  jacket=QLineEdit(str(item.cable.jacket_diameter_mm));form.addRow('Overall diameter (mm)',jacket)
  material=QComboBox();material.addItems(['PVC','silicone','cloth','none']);form.addRow('Jacket material',material)
  error=QLabel();form.addRow(error);button=QPushButton('Use cable');form.addRow(button)
  def accept():
   try:
    values=[dict(awg=int(table.cellWidget(i,0).currentText()),color=table.item(i,1).text(),insulation_mm=float(table.item(i,2).text()),insulation_material=table.cellWidget(i,3).currentText(),construction=table.cellWidget(i,4).currentText(),material=table.cellWidget(i,5).currentText()) for i in range(count.value())]
    from .model import Wire,Terminal
    for value in values:Wire(source=Terminal(component_id='a',terminal_id='a'),destination=Terminal(component_id='b',terminal_id='b'),**value)
    diameter=float(jacket.text())
    if diameter<max(v.get('insulation_mm',1.4) for v in values):raise ValueError('Jacket diameter must cover the largest insulated conductor')
    if diameter**2<sum(v.get('insulation_mm',1.4)**2 for v in values):raise ValueError('Combined insulated-core area exceeds the selected jacket cross-section; increase the diameter')
    item.specs=values;item.cable=item.cable.model_copy(update={'id':item.cable.id+'.'+identity(),'conductor_count':count.value(),'shielded':shield.isChecked(),'subshield_count':int(subshield.isChecked()),'jacket_diameter_mm':diameter,'jacket_material':material.currentText()})
   except (ValueError,TypeError) as issue:error.setText(str(issue));return
   dialog.accept()
  button.clicked.connect(accept);dialog.resize(1000,600)
  return item if dialog.exec()==QDialog.DialogCode.Accepted else None

 def terminate_cable(self,item,source,destination):
  dialog=QDialog(self);dialog.setObjectName('cable.terminations');dialog.setWindowTitle('Independent cable terminations')
  outer=QVBoxLayout(dialog);scroll=QScrollArea();scroll.setWidgetResizable(True);panel=QWidget();form=QFormLayout(panel);scroll.setWidget(panel);outer.addWidget(scroll)
  selectors=[]
  for i in range(len(item.specs)+int(item.shielded)+item.cable.subshield_count):
   role=('Shield / drain' if item.shielded and i==len(item.specs) else 'Conductive sub-shield') if i>=len(item.specs) else f'Conductor {i+1} / {item.specs[i]["color"]}'
   if i<len(item.terminal_roles):role+=' / '+item.terminal_roles[i]
   pair=[]
   for end in ('source','destination'):
    combo=QComboBox();combo.setObjectName(f'cable.{i}.{end}');combo.addItem('Choose independent terminal',None)
    for part in self.project.components.values():
     for pin in self.project.definition_for(part).terminals:combo.addItem(part.name+' / '+pin,(part.id,pin))
    if i==0:
     terminal=source if end=='source' else destination;target_pair=(terminal.component_id,terminal.terminal_id)
     combo.setCurrentIndex(next((j for j in range(combo.count()) if combo.itemData(j)==target_pair),0))
    form.addRow(role+' '+end,combo);pair.append(combo)
   selectors.append(pair)
  error=QLabel();outer.addWidget(error);button=QPushButton('Place cable');button.setObjectName('cable.commit');outer.addWidget(button)
  def create():
   try:
    terms=[]
    for pair in selectors:
     if any(c.currentData() is None for c in pair):raise ValueError('Assign all independent conductors and the shield')
     terms.append(tuple(Terminal(component_id=c.currentData()[0],terminal_id=c.currentData()[1]) for c in pair))
    candidate=self.project.model_copy(deep=True);cable=add_assembly(candidate,item,terms,controls=self.route_controls)
    Project.model_validate(candidate.model_dump())
   except ValueError as issue:error.setText(str(issue));return
   self.snapshot();self.project=candidate;self.selection=cable.id;dialog.accept()
  button.clicked.connect(create);dialog.resize(700,650)
  return dialog.exec()==QDialog.DialogCode.Accepted

 def inspect_cable(self,cable):
  self.inspect_pickup_cable(cable)

 def set_cable_point(self,key,name,text):
  points=parse_points(text)
  if len(points)!=1:raise ValueError('Supply one x,y,z position')
  setattr(self.project.cables[key],name,points[0])
  if name=='jacket_start':self.project.cables[key].pickup_exit_local=None
