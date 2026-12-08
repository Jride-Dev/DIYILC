"""Authored tube-stage regression: reviewed source pins, automatic drawn paths."""
import json,time
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QProcess
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton
from diyilc.visual_ui import VisualWorkspace
from diyilc.visual_review import VisualSession,VisualCandidate
from diyilc.schematic_import import source_reference
from diyilc.net_review import is_net

def exercise(w,folder,output):
 from diyilc.schematic_ui import ImportReview
 from diyilc.schematic_layout import compare_source
 from diyilc.model import save,load
 app=QApplication.instance();folder=Path(folder);output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
 review=json.loads((folder/'review.json').read_text());oracle=json.loads((folder/'oracle.json').read_text())
 raw=(folder/'tube_stage_clear.svg').read_bytes();source=source_reference(folder/'tube_stage_clear.svg',raw,'svg','manual_assisted')
 session=VisualSession(candidates={c['reference']:VisualCandidate(id=c['reference'],reference=c['reference'],kind=c['kind'],value=c['value'],bounds=c['bounds'],pins=c['pins'],functions=c['functions'],state='CONFIRMED',method='manual reviewed source terminals; functional identities only',evidence={'body_bounds':c['bounds']}) for c in review['components']})
 dialog=VisualWorkspace(source,w.definitions,session=session);dialog.show();app.processEvents();dialog.cancel_analysis();dialog.ocr.setChecked(False)
 def click(key):QTest.mouseClick(dialog.findChild(QPushButton,key),Qt.MouseButton.LeftButton);app.processEvents()
 try:
  click('trace.auto');started=time.monotonic()
  while dialog.process.state()!=QProcess.ProcessState.NotRunning and time.monotonic()-started<30:QTest.qWait(20)
  app.processEvents();assert 'auto_trace' in dialog.session.pages[0],dialog.status.text()
  groups=[c for c in dialog.session.candidates.values() if is_net(c) and len(c.evidence.get('terminals',[]))>1]
  actual={frozenset(':'.join(endpoint) for endpoint in g.evidence['terminals']) for g in groups};expected={frozenset(n) for n in oracle['nets']}
  assert actual==expected,(actual,expected)
  assert all(g.state!='CONFIRMED' for g in groups)
  dialog.tree.setFocus();QTest.keyClick(dialog.tree,Qt.Key.Key_A,Qt.KeyboardModifier.ControlModifier);click('trace.confirm')
  assert all(dialog.session.candidates[g.id].state=='CONFIRMED' for g in groups),dialog.status.text()
  reject=next(b for b in dialog.findChildren(QPushButton) if b.text()=='Reject remaining proposals');QTest.mouseClick(reject,Qt.MouseButton.LeftButton)
  errors=[]
  def packages():
   modal=QApplication.activeModalWidget()
   try:
    from PySide6.QtCore import QPoint
    assert isinstance(modal,ImportReview);modal.preset.setCurrentText('amplifier');QTest.mouseClick(modal.ack,Qt.MouseButton.LeftButton,pos=QPoint(8,modal.ack.height()//2));QTest.mouseClick(modal.findChild(QPushButton,'import.generate'),Qt.MouseButton.LeftButton)
   except Exception as exc:errors.append(str(exc));modal.reject()
  QTimer.singleShot(0,packages);click('visual.generate');assert not errors,errors;assert dialog.project,dialog.status.text()
  project=dialog.project;ir=project.imported_schematic.ir
  assert {frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets}==expected
  assert set(ir.components['V1'].pins)=={'plate','grid','cathode'}
  assert any('High-voltage' in warning for warning in project.imported_schematic.warnings)
  assert compare_source(project)['connectivity_match']
  path=output.with_suffix('.diyilc');save(project,path);assert load(path).model_dump()==project.model_dump()
  w.project=project;w.refresh()
  for mode in ('Schematic','2D Layout','3D Layout'):w.modes.setCurrentText(mode);app.processEvents()
  dialog.grab().save(str(output.with_suffix('.png')))
  return {'components':len(ir.components),'nets':len(ir.nets),'source_terminal_count':sum(len(c.pins) for c in ir.components.values()),'independent_oracle_match':True,'false_proposed_connections':0,'manual_conductor_traces':0,'reviewed_source_terminal_seeds':True,'source_review_cost_not_measured':True,'high_voltage_warning_retained':True,'save_reopen':True,'scope':'Authored regression with plate and cathode resistors; reviewed functional source terminals supplied, no socket numbering'}
 finally:dialog.reject();app.processEvents()
