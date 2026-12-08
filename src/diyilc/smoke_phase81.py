"""Native gestures in the frozen executable plus every production-asset gate."""
import json,traceback
from pathlib import Path
from PySide6.QtCore import Qt,QPointF,QEvent,QTimer
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QTreeWidgetItemIterator,QDialog,QComboBox,QPushButton,QLabel
from .model import Project,Terminal,load
from .phase81 import make_phase81_demo
from .rename_stress import exercise
from .electrical import analyze

def library_click(w,key):
 w.search.setText(key);it=QTreeWidgetItemIterator(w.parts)
 while it.value():
  item=it.value()
  if item.data(0,Qt.ItemDataRole.UserRole)==key:
   w.parts.scrollToItem(item);QTest.mouseClick(w.parts.viewport(),Qt.MouseButton.LeftButton,pos=w.parts.visualItemRect(item).center());return
  it+=1
 raise AssertionError('Missing library item '+key)

def motion(widget,pos):
 QApplication.sendEvent(widget,QMouseEvent(QEvent.Type.MouseMove,QPointF(pos),QPointF(widget.mapToGlobal(pos)),Qt.MouseButton.NoButton,Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier));QApplication.processEvents()

def run(w,output):
 output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);checks=[]
 try:
  stress=exercise(w,make_phase81_demo(),8,output.parent/(output.stem+'-stress'))
  checks.append('Native Return/focus-out rename stress: 16 edits across two wired potentiometers, movement, Split View and reload; VTK actors preserved')
  w.clean=w.project.model_dump_json();w.replace(Project());w.canvas.resetTransform();w.canvas.scale(2,2);w.canvas.centerOn(0,0)
  view=w.canvas.viewport();library_click(w,'production.potentiometer.24_split');point=w.canvas.mapFromScene(QPointF(20,20));motion(view,point)
  assert not w.project.components and len(w.canvas.project.components)==1
  QTest.keyClick(w,Qt.Key.Key_R);QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=point);QApplication.processEvents()
  assert len(w.project.components)==1 and w.project.components[w.selection].orientation[2]==90
  w.restore(w.history,w.future);assert not w.project.components
  w.restore(w.future,w.history);assert len(w.project.components)==1
  library_click(w,'production.switch.blade5_open');motion(view,point);QTest.mouseClick(view,Qt.MouseButton.RightButton,pos=point);assert w.canvas.tool=='select' and len(w.project.components)==1
  checks.append('Actual catalog click, no-button ghost movement, R rotation, placement, undo/redo and right-click cancellation')
  w.clean=w.project.model_dump_json();p=make_phase81_demo();p.wires={};p.cables={};w.replace(p);w.fit();QApplication.processEvents()
  pots=[c for c in p.components.values() if p.definition_for(c).shape=='pot'];pickup=next(c for c in p.components.values() if c.definition_id=='production.pickup.traditional_49');switch=next(c for c in p.components.values() if p.definition_for(c).shape=='switch')
  def screen(t):return w.canvas.mapFromScene(QPointF(*w.project.endpoint(t)[:2]))
  def click(t):QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=screen(t));QApplication.processEvents()
  a=Terminal(component_id=pots[0].id,terminal_id='lug_1');b=Terminal(component_id=pots[1].id,terminal_id='wiper')
  library_click(w,'wire.generic.cloth.yellow');click(a);bend=w.canvas.mapFromScene(QPointF(35,60));motion(view,bend);assert w.canvas.lead_preview is not None
  QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=bend);assert len(w.route_controls)==1
  QTest.keyClick(w,Qt.Key.Key_Backspace);assert not w.route_controls
  QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=bend);click(b);assert len(w.project.wires)==1
  checks.append('Cloth wire catalog, click-source/move/click-destination, live preview, bend insertion and Backspace')
  library_click(w,'cable.physical.generic.four_conductor_pickup');pins=['coil_a_start','coil_a_finish','coil_b_start','coil_b_finish','shield'];targets=['pole_a_common','pole_a_throw_1','pole_a_throw_2','pole_a_throw_3','pole_b_common']
  click(Terminal(component_id=pickup.id,terminal_id=pins[0]));issues=[]
  def assign():
   dialog=QApplication.activeModalWidget()
   if not isinstance(dialog,QDialog):issues.append('No termination dialog');return
   try:
    for i,(pin,target) in enumerate(zip(pins,targets)):
     for end,pair in [('source',(pickup.id,pin)),('destination',(switch.id,target))]:
      combo=dialog.findChild(QComboBox,f'cable.{i}.{end}');combo.setCurrentIndex(next(j for j in range(combo.count()) if combo.itemData(j)==pair))
    QTest.mouseClick(dialog.findChild(QPushButton,'cable.commit'),Qt.MouseButton.LeftButton)
    if dialog.isVisible():issues.extend(label.text() for label in dialog.findChildren(QLabel));dialog.reject()
   except Exception:issues.append(traceback.format_exc());dialog.reject()
  QTimer.singleShot(30,assign);click(Terminal(component_id=switch.id,terminal_id=targets[0]));assert not issues,issues
  assert len(w.project.cables)==1 and len(w.project.wires)==6
  c=next(iter(w.project.cables.values()));assert len(c.conductors)==5
  before=analyze(w.project).nets;start=c.jacket_end
  handle=next(i for i in w.canvas.scene().items() if i.data(2)=='cable_point' and i.data(3)=='jacket_end');pos=w.canvas.mapFromScene(handle.sceneBoundingRect().center())
  QTest.mousePress(view,Qt.MouseButton.LeftButton,pos=pos);motion(view,w.canvas.mapFromScene(QPointF(start[0]+10,start[1]+15)));QTest.mouseRelease(view,Qt.MouseButton.LeftButton,pos=pos)
  assert c.jacket_end!=start and analyze(w.project).nets==before
  w.path=output.with_name(output.stem+'-interaction.diyilc');assert w.save();assert load(w.path)==w.project
  assert any(owner==c.id for owner,_ in w.viewport.actors.values())
  w.search.clear();w.fit();QApplication.processEvents()
  from .capture import capture_window
  capture_window(w,output.with_name(output.stem+'-interaction.png'))
  checks.append('One four-conductor assembly with independent shield, five native termination rows, draggable shared breakout, 2D/3D and roundtrip')
  from .smoke_phase8 import run as asset_checks
  asset_output=output.with_name(output.stem+'-assets.json');assert asset_checks(w,asset_output)==0
  assets=json.loads(asset_output.read_text(encoding='utf-8'))
  result={**assets,'checks':checks+assets['checks'],'phase81':True,'rename_stress':stress,'schema':8};code=0
 except Exception:
  result={'success':False,'checks':checks,'error':traceback.format_exc()};code=1
  w.clean=w.project.model_dump_json();w.close()
 output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return code
