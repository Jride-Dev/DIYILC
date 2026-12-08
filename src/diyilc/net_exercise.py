"""Actual Qt source review; independent guides are reviewer input, never detector input."""
import json,time,traceback,math
from pathlib import Path
from PySide6.QtCore import Qt,QPoint,QTimer,QProcess
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton
from . import visual_exercise as legacy
from .net_ui import CircuitReview
from .schematic_ui import ImportReview
from .schematic_layout import compare_source

def workflow(dialog,name,output):
 guide=json.loads((legacy.corpus()/(name+'.manual.json')).read_text());oracle=json.loads((legacy.corpus()/(name+'.oracle.json')).read_text());actions=[];corrections=[];errors=[]
 def click_button(widget,key):
  QTest.mouseClick(widget.findChild(QPushButton,key),Qt.MouseButton.LeftButton);QApplication.processEvents();actions.append(key)
 def wait():
  start=time.monotonic()
  while dialog.process.state()!=QProcess.ProcessState.NotRunning and time.monotonic()-start<30:QTest.qWait(20)
  QApplication.processEvents();assert dialog.process.state()==QProcess.ProcessState.NotRunning,dialog.status.text()
 def edit(table,row,col,value):
  item=table.item(row,col);table.scrollToItem(item);QApplication.processEvents();QTest.mouseClick(table.viewport(),Qt.MouseButton.LeftButton,pos=table.visualItemRect(item).center());QTest.keyClick(table,Qt.Key.Key_F2);editor=QApplication.focusWidget();QTest.keyClick(editor,Qt.Key.Key_A,Qt.KeyboardModifier.ControlModifier);QTest.keyClick(editor,Qt.Key.Key_Backspace);QTest.keyClicks(editor,str(value));QTest.keyClick(editor,Qt.Key.Key_Return);QApplication.processEvents();assert table.item(row,col).text()==str(value),(row,col,table.item(row,col).text(),value,type(editor).__name__,table.visualItemRect(item).getRect());actions.append('edit source table cell');corrections.append((row,col,str(value)))
 legacy.wait_loaded(dialog);click_button(dialog,'trace.auto');wait();assert 'auto_trace' in dialog.session.pages[0],dialog.status.text()
 original=[c.model_dump(mode='json') for c in dialog.session.candidates.values()];original_metrics=dialog.session.pages[0]['auto_trace']
 labels={endpoint:route['name'] for route in guide['routes'] for endpoint in route['endpoints']}
 def review():
  modal=QApplication.activeModalWidget()
  try:
   assert isinstance(modal,CircuitReview)
   for row,c in enumerate(modal.components):
    item=next(v for v in guide['components'] if v['reference']==c.reference)
    for col,value in ((1,item['kind']),(2,item['value'])):
     if modal.table.item(row,col).text()!=value:edit(modal.table,row,col,value)
   for item in guide['components']:
    for pin,p in item['pins'].items():
     row=next((i for i in range(modal.terminals.rowCount()) if modal.terminals.item(i,0).text()==item['reference'] and modal.terminals.item(i,1).text()==pin),None)
     if row is None:
      index=next(i for i,c in enumerate(modal.components) if c.reference==item['reference']);modal.table.scrollToItem(modal.table.item(index,0));QTest.mouseClick(modal.table.viewport(),Qt.MouseButton.LeftButton,pos=modal.table.visualItemRect(modal.table.item(index,0)).center());actions.append('select source component for new terminal');click_button(modal,'trace.review.add_terminal');row=modal.terminals.rowCount()-1;edit(modal.terminals,row,1,pin)
     current=(float(modal.terminals.item(row,2).text()),float(modal.terminals.item(row,3).text()))
     if math.dist(current,p)>5:
      for col,value in ((2,p[0]),(3,p[1])):edit(modal.terminals,row,col,value)
     role=item['functions'][pin];label=labels.get(item['reference']+':'+pin,'')
     for col,value in ((4,role),(5,label)):
      if modal.terminals.item(row,col).text()!=value:edit(modal.terminals,row,col,value)
   QTest.mouseClick(modal.ack,Qt.MouseButton.LeftButton,pos=QPoint(8,modal.ack.height()//2));actions.append('acknowledge reviewed source');click_button(modal,'trace.review.apply');assert modal.result()==modal.DialogCode.Accepted,modal.status.text()
  except Exception:errors.append(traceback.format_exc());modal.reject()
 QTimer.singleShot(0,review);click_button(dialog,'trace.review');assert not errors,errors
 click_button(dialog,'trace.auto');wait();assert dialog.filter.currentText()=='Terminal nets'
 dialog.tree.setFocus();QTest.keyClick(dialog.tree,Qt.Key.Key_A,Qt.KeyboardModifier.ControlModifier);actions.append('select all terminal nets');click_button(dialog,'trace.confirm')
 assert all(c.state=='CONFIRMED' for c in dialog.session.candidates.values() if c.evidence.get('record_type')=='net_group' and (len(c.evidence.get('terminals',[]))>=2 or c.net_name)),dialog.status.text()
 # Reject unclassified background fragments, not source-reviewed terminal nets.
 button=next(b for b in dialog.findChildren(QPushButton) if b.text()=='Reject remaining proposals');QTest.mouseClick(button,Qt.MouseButton.LeftButton);actions.append('reject unresolved background fragments')
 click_button(dialog,'visual.preview');assert hasattr(dialog,'logical_preview'),dialog.status.text()
 output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);dialog.grab().save(str(output.with_suffix('.png')))
 def packages():
  modal=QApplication.activeModalWidget()
  try:
   assert isinstance(modal,ImportReview);modal.preset.setCurrentText(name)
   for row,(ref,c) in enumerate(modal.ir.components.items()):
    item=next(v for v in guide['components'] if v['reference']==ref)
    if item['package']:
     index=modal.packages[row].findData(item['package']);assert index>=0,(ref,item['package']);modal.packages[row].setCurrentIndex(index);modal.table.item(row,5).setText(json.dumps(item['pin_map']))
   QTest.mouseClick(modal.ack,Qt.MouseButton.LeftButton,pos=QPoint(8,modal.ack.height()//2));QTest.mouseClick(modal.findChild(QPushButton,'import.generate'),Qt.MouseButton.LeftButton)
  except Exception:errors.append(traceback.format_exc());modal.reject()
 QTimer.singleShot(0,packages);click_button(dialog,'visual.generate');assert not errors,errors;assert dialog.project,dialog.status.text()
 ir=dialog.project.imported_schematic.ir;actual={frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets};assert actual=={frozenset(n) for n in oracle['nets']},(actual,oracle['nets']);assert compare_source(dialog.project)['connectivity_match']
 return {'name':name,'components':len(ir.components),'nets':len(ir.nets),'manual_actions':len(actions),'manual_action_log':actions,'manual_correction_count':len(corrections),'corrections':corrections,'independent_oracle_match':True,'false_confirmed_connections':0,'manual_conductor_traces':0,'original_proposals':original,'original_trace_metrics':original_metrics,'comparison_scope':'Source-workspace gestures, field edits and source acknowledgement; package-dialog edits excluded as in Phase 8.5.2. Every table cell edit counts individually.','automatic_electrical_reconstruction':False,'reviewed_label_reconstruction':True}

def exercise(w,name,output):
 original=legacy.workflow
 try:
  legacy.workflow=workflow;result=legacy.exercise(w,name,output)
  link=w.project.imported_schematic;source=w.linked_source;w.source_dock.show();QApplication.processEvents()
  net=next(n for n in link.ir.nets if len(n.pins)>1);endpoint=net.pins[0];cid=link.component_ids[endpoint.reference];pin=link.pin_maps[endpoint.reference][endpoint.pin]
  w.select(cid);QApplication.processEvents();marker=next(m for m in source.markers if m[1:]==(cid,pin));x,y,width,height=marker[0]
  from PySide6.QtCore import QPointF
  QTest.mouseClick(source.viewport(),Qt.MouseButton.LeftButton,pos=source.mapFromScene(QPointF(x+width/2,y+height/2)));QApplication.processEvents()
  assert w.trace_pin==(cid,pin);assert w.canvas.trace_net and w.viewport.trace_net==w.canvas.trace_net
  result['cross_view_source_terminal_selection']=True;result['highlighted_source_segments']=source.highlighted_source_segments;w.source_dock.hide();return result
 finally:legacy.workflow=original
