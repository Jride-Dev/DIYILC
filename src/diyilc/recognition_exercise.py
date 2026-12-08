"""Reproducible assisted review using real Qt events and independent human-edit guides.
Guide data is used only to act as a reviewer, never passed to the recognizer.
"""
import json,time,traceback,math
from pathlib import Path
from PySide6.QtCore import Qt,QPointF,QPoint,QTimer,QProcess
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton,QDialog
from . import visual_exercise as legacy
from .schematic_ui import ImportReview
from .schematic_layout import compare_source

def workflow(dialog,name,output):
 guide=json.loads((legacy.corpus()/(name+'.manual.json')).read_text());actions=[];corrections=[]
 def button(key):
  widget=dialog.findChild(QPushButton,key);assert widget,key;QTest.mouseClick(widget,Qt.MouseButton.LeftButton);QApplication.processEvents();actions.append(key)
 def text(widget,value):
  QTest.mouseClick(widget,Qt.MouseButton.LeftButton);widget.selectAll();QTest.keyClicks(widget,value);QApplication.processEvents();actions.append('edit '+widget.objectName())
 def select(key):
  dialog.filter.setCurrentText('Active decisions');dialog.tree.clearSelection()
  item=next(dialog.tree.topLevelItem(i) for i in range(dialog.tree.topLevelItemCount()) if dialog.tree.topLevelItem(i).data(0,Qt.ItemDataRole.UserRole)==key)
  dialog.tree.scrollToItem(item);QApplication.processEvents();QTest.mouseClick(dialog.tree.viewport(),Qt.MouseButton.LeftButton,pos=dialog.tree.visualItemRect(item).center());QApplication.processEvents();actions.append('select proposal')
 def click(p):
  QTest.mouseClick(dialog.view.viewport(),Qt.MouseButton.LeftButton,pos=dialog.view.mapFromScene(QPointF(*p)));QApplication.processEvents();actions.append('source click')
 legacy.wait_loaded(dialog);button('visual.recognize');started=time.monotonic()
 while dialog.process.state()!=QProcess.ProcessState.NotRunning and time.monotonic()-started<30:QTest.qWait(20)
 QApplication.processEvents();assert 'recognition' in dialog.frames[0],dialog.status.text()
 original=[c.model_dump(mode='json') for c in dialog.session.candidates.values() if c.state!='REJECTED'];refs={}
 for item in guide['components']:
  candidate=next((c for c in dialog.session.candidates.values() if c.reference==item['reference'] and c.category=='component'),None)
  if not candidate:
   button('visual.tool.component');x,y,w,h=item['bounds'];click((x,y));click((x+w,y+h));candidate=dialog.session.candidates[dialog.selected];text(dialog.reference,item['reference']);corrections.append(item['reference']+': missing component')
  else:select(candidate.id)
  refs[item['reference']]=candidate.id;changed=False
  if candidate.kind!=item['kind']:
   dialog.kind.setFocus();QTest.keyClick(dialog.kind,Qt.Key.Key_Home)
   for _ in range(dialog.kind.findText(item['kind'])):QTest.keyClick(dialog.kind,Qt.Key.Key_Down)
   actions.append('choose component family');changed=True;corrections.append(item['reference']+': symbol family')
  if candidate.value!=item['value']:text(dialog.value,item['value']);changed=True;corrections.append(item['reference']+': text value')
  if candidate.functions!=item['functions'] or set(candidate.pins)!=set(item['pins']):
   text(dialog.pins,', '.join(p+':'+f for p,f in item['functions'].items()));changed=True;corrections.append(item['reference']+': terminal identities/functions')
  if changed or candidate.unresolved:button('visual.apply')
  needed=[(pin,p) for pin,p in item['pins'].items() if pin not in candidate.pins or math.dist(candidate.pins[pin],p)>5]
  if needed:
   button('visual.tool.pin')
   for pin,p in needed:dialog.pin.setCurrentText(pin);click(p);corrections.append(item['reference']+': terminal location '+pin)
  button('visual.confirm');assert candidate.state=='CONFIRMED',dialog.status.text()
 # Accept only proposals matching the independently authored review guide.
 wanted={frozenset(route['endpoints']):route for route in guide['routes']};accepted=set();good=[];bad=[]
 byid={key:ref for ref,key in refs.items()}
 for c in dialog.session.candidates.values():
  if c.state=='CONFIRMED' or c.category=='text':continue
  if c.category=='path':
   pair=frozenset(byid.get(key,'?')+':'+pin for key,pin in c.endpoints);route=wanted.get(pair)
   if route and c.net_name==route['name'] and c.domain==route['domain'] and not c.unresolved:good.append(c.id);accepted.add(pair);continue
  if c.state!='REJECTED':bad.append(c.id)
 def batch(keys,key):
  if not keys:return
  dialog.tree.clearSelection()
  first=True
  for i in range(dialog.tree.topLevelItemCount()):
   item=dialog.tree.topLevelItem(i)
   if item.data(0,Qt.ItemDataRole.UserRole) in keys:
    dialog.tree.scrollToItem(item);QApplication.processEvents();QTest.mouseClick(dialog.tree.viewport(),Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier if first else Qt.KeyboardModifier.ControlModifier,pos=dialog.tree.visualItemRect(item).center());actions.append('select proposal');first=False
  button(key)
 batch(bad,'visual.reject_selected');batch(good,'visual.confirm_selected')
 for route in guide['routes']:
  if frozenset(route['endpoints']) in accepted:continue
  text(dialog.net,route['name']);dialog.domain.setCurrentText(route['domain']);button('visual.tool.trace')
  for endpoint in route['endpoints']:
   ref,pin=endpoint.split(':');click(dialog.session.candidates[refs[ref]].pins[pin])
  button('visual.confirm');assert dialog.session.candidates[dialog.selected].state=='CONFIRMED',dialog.status.text();corrections.append('Manual connection '+route['name'])
 assert dialog.session.unresolved_count()==0,[(c.reference,c.category,c.state) for c in dialog.session.candidates.values() if c.state not in ('CONFIRMED','REJECTED')]
 button('visual.preview');assert hasattr(dialog,'logical_preview'),dialog.status.text()
 output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);dialog.grab().save(str(output.with_suffix('.png')))
 errors=[]
 def packages():
  modal=QApplication.activeModalWidget()
  try:
   assert isinstance(modal,ImportReview);modal.preset.setCurrentText(name)
   for row,(ref,c) in enumerate(modal.ir.components.items()):
    item=next(p for p in guide['components'] if p['reference']==ref)
    if item['package']:
     combo=modal.packages[row];index=combo.findData(item['package']);assert index>=0,(ref,item['package']);combo.setCurrentIndex(index);modal.table.item(row,5).setText(json.dumps(item['pin_map']))
   QTest.mouseClick(modal.ack,Qt.MouseButton.LeftButton,pos=QPoint(8,modal.ack.height()//2));QTest.mouseClick(modal.findChild(QPushButton,'import.generate'),Qt.MouseButton.LeftButton)
  except Exception:errors.append(traceback.format_exc());modal.reject()
 QTimer.singleShot(0,packages);button('visual.generate');assert not errors,errors;assert dialog.project,dialog.status.text()
 oracle=json.loads((legacy.corpus()/(name+'.oracle.json')).read_text());ir=dialog.project.imported_schematic.ir
 actual={frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets};assert actual=={frozenset(n) for n in oracle['nets']},(actual,oracle['nets']);assert compare_source(dialog.project)['connectivity_match']
 baseline={'pedal':135,'amplifier':129,'guitar':156}[name]
 return {'name':name,'recognition_backend':dialog.frames[0]['recognition']['ocr'],'components':len(ir.components),'nets':len(ir.nets),'manual_actions':len(actions),'baseline_actions':baseline,'manual_action_log':actions,'manual_correction_count':len(corrections),'corrections':corrections,'independent_oracle_match':True,'automatic_electrical_reconstruction':not any(c.startswith('Manual connection') for c in corrections),'original_proposals':original,'comparison_scope':'Source review workspace operations; package-dialog edits excluded in both versions. Selection and family choices are included here.'}

def exercise(w,name,output):
 original=legacy.workflow
 try:legacy.workflow=workflow;return legacy.exercise(w,name,output)
 finally:legacy.workflow=original
