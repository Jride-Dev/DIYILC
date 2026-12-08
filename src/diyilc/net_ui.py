"""One source-review table, keeping source IDs/positions and explicit label decisions visible."""
import math,json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QTableWidget,QTableWidgetItem,QPushButton,QCheckBox
from .schematic_symbols import symbol_registry

class CircuitReview(QDialog):
 def __init__(self,workspace):
  super().__init__(workspace);self.workspace=workspace;self.setWindowTitle('Review circuit source — terminals and net labels');self.resize(1280,820);layout=QVBoxLayout(self)
  layout.addWidget(QLabel('Review each source identity, terminal and label against the drawing. Unknown package pin numbers remain unspecified. Applying is explicit source confirmation; no nets are confirmed here.',wordWrap=True))
  self.components=[c for c in workspace.session.candidates.values() if c.category=='component' and c.page==workspace.page.value()-1 and c.state!='REJECTED'];self.table=QTableWidget(len(self.components),3);self.table.setObjectName('trace.review.components');self.table.setHorizontalHeaderLabels(['Source reference','Electrical family','Original value / part']);layout.addWidget(self.table)
  labels={}
  for e in workspace.session.pages.get(workspace.page.value()-1,{}).get('auto_trace',{}).get('label_assignments',[]):labels[(e['component'],e['pin'])]=e['label']
  rows=[]
  for i,c in enumerate(self.components):
   for j,value in enumerate((c.reference,c.kind,c.value)):self.table.setItem(i,j,QTableWidgetItem(value))
   for pin,p in c.pins.items():rows.append((c.reference,pin,p[0],p[1],c.functions.get(pin,'unknown'),labels.get((c.id,pin),'')))
  self.terminals=QTableWidget(len(rows),6);self.terminals.setObjectName('trace.review.terminals');self.terminals.setHorizontalHeaderLabels(['Component','Source terminal ID','Source X','Source Y','Source function','Explicit net label']);layout.addWidget(self.terminals,2)
  for i,row in enumerate(rows):
   for j,value in enumerate(row):self.terminals.setItem(i,j,QTableWidgetItem(str(value)))
  self.table.resizeColumnsToContents();self.terminals.resizeColumnsToContents();self.status=QLabel();layout.addWidget(self.status)
  buttons=QHBoxLayout();layout.addLayout(buttons)
  add=QPushButton('Add source terminal');add.setObjectName('trace.review.add_terminal');add.clicked.connect(self.add_terminal);buttons.addWidget(add)
  remove=QPushButton('Remove selected terminals');remove.setObjectName('trace.review.remove_terminal');remove.clicked.connect(self.remove_terminals);buttons.addWidget(remove)
  self.ack=QCheckBox('I reviewed all listed source terminals and labels');self.ack.setObjectName('trace.review.ack');buttons.addWidget(self.ack)
  apply=QPushButton('Apply reviewed source');apply.setObjectName('trace.review.apply');apply.clicked.connect(self.apply);buttons.addWidget(apply)
  close=QPushButton('Cancel');close.clicked.connect(self.reject);buttons.addWidget(close)
 def add_terminal(self):
  row=self.terminals.rowCount();self.terminals.insertRow(row);ref=self.table.item(max(0,self.table.currentRow()),0).text() if self.table.rowCount() else ''
  for j,value in enumerate((ref,'source_new','0','0','unknown','')):self.terminals.setItem(row,j,QTableWidgetItem(value))
  self.terminals.scrollToBottom()
 def remove_terminals(self):
  for row in sorted({i.row() for i in self.terminals.selectedIndexes()},reverse=True):self.terminals.removeRow(row)
 def apply(self):
  try:
   if not self.ack.isChecked():raise ValueError('Review the source and acknowledge the terminal/label table first')
   trial=self.workspace.session.model_copy(deep=True);refs={};keys=[]
   for row,old in enumerate(self.components):
    c=trial.candidates[old.id];ref=self.table.item(row,0).text().strip();kind=self.table.item(row,1).text().strip()
    if kind not in symbol_registry():raise ValueError(ref+': unknown electrical family')
    if ref in refs:raise ValueError('Duplicate component reference '+ref)
    c.evidence.setdefault('machine_before_user_review',{'reference':c.reference,'kind':c.kind,'value':c.value,'pins':c.model_dump(mode='json')['pins'],'functions':dict(c.functions)});c.reference=ref;c.kind=kind;c.value=self.table.item(row,2).text();c.pins={};c.functions={};c.evidence['reviewed_terminal_labels']={};c.unresolved=[];c.state='PROPOSED';refs[ref]=c;keys.append(c.id)
   for row in range(self.terminals.rowCount()):
    ref,pin,x,y,function,label=[self.terminals.item(row,j).text().strip() if self.terminals.item(row,j) else '' for j in range(6)]
    if ref not in refs or not pin or not function:raise ValueError('Every source terminal needs a known component, ID and function')
    c=refs[ref];point=(float(x),float(y))
    if not all(math.isfinite(v) for v in point):raise ValueError('Source positions must be finite')
    if pin in c.pins:raise ValueError(ref+': duplicate source terminal '+pin)
    c.pins[pin]=point;c.functions[pin]=function;c.evidence['reviewed_terminal_labels'][pin]=label
   # Existing reviewed wires may never silently lose an endpoint on table edits.
   for path in trial.candidates.values():
    if path.category=='path' and path.state=='CONFIRMED':
     for cid,pin in path.endpoints:
      if cid in keys and pin not in trial.candidates[cid].pins:raise ValueError('Edit would invalidate an existing confirmed conductor; split/review it explicitly first')
   trial.confirm_many(keys)
   for key in keys:trial.candidates[key].corrections.append('User reviewed source table including terminal positions/functions and explicit labels')
   self.workspace.snapshot();self.workspace.session=trial;self.workspace.refresh_tree();self.workspace.redraw();self.accept()
  except (ValueError,KeyError,TypeError) as exc:self.status.setText(str(exc))
