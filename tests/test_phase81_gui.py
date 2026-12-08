"""Real Qt gestures for rename lifetime and non-drag placement regressions."""
import pytest
from PySide6.QtCore import Qt,QPointF,QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QLineEdit,QTreeWidgetItemIterator,QScrollArea
from diyilc.desktop import Window
from diyilc.model import Project,catalog,Terminal,Wire,save,load

@pytest.fixture
def gui():
 app=QApplication.instance() or QApplication([]);w=Window();w.show();app.processEvents()
 yield w
 w.clean=w.project.model_dump_json();w.close();app.processEvents()

def move_mouse(widget,pos):
 QApplication.sendEvent(widget,QMouseEvent(QEvent.Type.MouseMove,QPointF(pos),QPointF(widget.mapToGlobal(pos)),Qt.MouseButton.NoButton,Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier))
 QApplication.processEvents()

def click_library(w,key):
 w.search.setText(key);it=QTreeWidgetItemIterator(w.parts)
 while it.value():
  item=it.value()
  if item.data(0,Qt.ItemDataRole.UserRole)==key:
   w.parts.scrollToItem(item);QTest.mouseClick(w.parts.viewport(),Qt.MouseButton.LeftButton,pos=w.parts.visualItemRect(item).center());return
  it+=1
 raise AssertionError(key)

def test_rename_stress_actual_return_and_focus_after_move_wires_reload(gui,tmp_path):
 w=gui;p=Project();d=catalog()['production.potentiometer.24_split'];parts=[p.add(d.definition_id,d,x*45,0) for x in range(3)]
 wire=Wire(source=Terminal(component_id=parts[0].id,terminal_id='wiper'),destination=Terminal(component_id=parts[1].id,terminal_id='lug_1'));p.wires[wire.id]=wire
 w.replace(p);w.modes.setCurrentText('Split View');QApplication.processEvents()
 for cycle in range(4):
  if cycle==1:
   w.move(parts[0].id,5,10,True)
  if cycle==2:
   save(w.project,tmp_path/'rename.diyilc');w.clean=w.project.model_dump_json();w.replace(load(tmp_path/'rename.diyilc'))
  for part in parts:
   w.select(part.id);QApplication.processEvents()
   actors=set(w.viewport.actors)
   for i in range(8):
    field=w.findChild(QLineEdit,'inspector.Name');assert field is not None
    next(s for s in w.findChildren(QScrollArea) if s.isAncestorOf(field)).ensureWidgetVisible(field);w.activateWindow();QTest.mouseClick(field,Qt.MouseButton.LeftButton);QApplication.processEvents()
    field.selectAll();QTest.keyClicks(field,f'Pot {cycle}-{i}')
    if i%2:QTest.mouseClick(w.search,Qt.MouseButton.LeftButton)
    else:QTest.keyClick(field,Qt.Key.Key_Return)
    QApplication.processEvents()
    assert w.project.components[part.id].name==f'Pot {cycle}-{i}'
    assert set(w.viewport.actors)==actors # metadata never rebuilds native geometry
 assert len(w.project.wires)==1

def test_click_move_click_preview_rotation_cancel_and_undo(gui):
 w=gui;w.replace(Project());w.canvas.resetTransform();w.canvas.scale(3,3)
 key='production.potentiometer.24_split';click_library(w,key)
 assert w.canvas.tool=='place'
 view=w.canvas.viewport();pos=w.canvas.mapFromScene(QPointF(20,25));move_mouse(view,pos)
 assert not w.project.components and len(w.canvas.project.components)==1
 assert any(i.opacity()==.45 for i in w.canvas.scene().items())
 QTest.keyClick(w,Qt.Key.Key_R)
 assert w.pending_rotation==90
 QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=pos);QApplication.processEvents()
 part=w.project.components[w.selection];assert part.orientation[2]==90 and part.position[:2]==(20,25)
 assert w.canvas.tool=='select' and len(w.project.components)==1
 w.restore(w.history,w.future);assert not w.project.components
 w.restore(w.future,w.history);assert len(w.project.components)==1
 click_library(w,key);move_mouse(view,pos)
 QTest.mouseClick(view,Qt.MouseButton.RightButton,pos=pos);assert w.canvas.tool=='select' and len(w.canvas.project.components)==1
 click_library(w,key);click_library(w,'production.switch.blade5_open')
 assert len(w.project.components)==1 and w.placement=='production.switch.blade5_open'
 QTest.keyClick(w,Qt.Key.Key_Escape);assert w.canvas.tool=='select'

def test_click_wire_and_cable_breakout_native_ui(gui,tmp_path):
 from PySide6.QtCore import QTimer
 from PySide6.QtWidgets import QDialog,QComboBox,QPushButton,QToolButton,QColorDialog,QLabel
 from PySide6.QtGui import QColor
 from diyilc.phase81 import make_phase81_demo
 from diyilc.electrical import analyze
 w=gui;p=make_phase81_demo();p.wires={};p.cables={};w.replace(p);w.modes.setCurrentText('Split View');w.fit();QApplication.processEvents()
 pots=[c for c in p.components.values() if p.definition_for(c).shape=='pot'];pickup=next(c for c in p.components.values() if c.definition_id=='production.pickup.traditional_49');switch=next(c for c in p.components.values() if p.definition_for(c).shape=='switch')
 view=w.canvas.viewport()
 def screen(term):return w.canvas.mapFromScene(QPointF(*w.project.endpoint(term)[:2]))
 def click(term):QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=screen(term));QApplication.processEvents()
 a=Terminal(component_id=pots[0].id,terminal_id='lug_1');b=Terminal(component_id=pots[1].id,terminal_id='wiper')
 click_library(w,'wire.generic.cloth.yellow');click(a)
 bend=w.canvas.mapFromScene(QPointF(35,60));move_mouse(view,bend);assert w.canvas.lead_preview is not None and not w.project.wires
 QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=bend);assert len(w.route_controls)==1
 QTest.keyClick(w,Qt.Key.Key_Backspace);assert not w.route_controls
 QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=bend);move_mouse(view,screen(b));click(b)
 assert len(w.project.wires)==1 and w.pending is None
 wire=w.project.wires[w.selection];assert wire.insulation_material=='cloth' and len(wire.controls)==1
 gauge=w.findChild(QComboBox,'wire.awg');area=next(s for s in w.findChildren(QScrollArea) if s.isAncestorOf(gauge));area.ensureWidgetVisible(gauge)
 gauge.setFocus();QTest.keyClick(gauge,Qt.Key.Key_Down);QApplication.processEvents();assert w.project.wires[wire.id].awg==23
 color=w.findChild(QToolButton,'wire.color');area.ensureWidgetVisible(color)
 def accept_color():
  dialog=QApplication.activeModalWidget();assert isinstance(dialog,QColorDialog);dialog.setCurrentColor(QColor('#227744'));dialog.accept()
 QTimer.singleShot(30,accept_color);QTest.mouseClick(color,Qt.MouseButton.LeftButton);QApplication.processEvents();assert w.project.wires[wire.id].color=='#227744'
 click_library(w,'cable.physical.generic.four_conductor_pickup')
 pins=['coil_a_start','coil_a_finish','coil_b_start','coil_b_finish','shield'];targets=['pole_a_common','pole_a_throw_1','pole_a_throw_2','pole_a_throw_3','pole_b_common']
 source=Terminal(component_id=pickup.id,terminal_id=pins[0]);destination=Terminal(component_id=switch.id,terminal_id=targets[0]);click(source)
 errors=[]
 def assign():
  dialog=QApplication.activeModalWidget();assert isinstance(dialog,QDialog) and dialog.objectName()=='cable.terminations'
  for i,(pin,target) in enumerate(zip(pins,targets)):
   for end,pair in [('source',(pickup.id,pin)),('destination',(switch.id,target))]:
    combo=dialog.findChild(QComboBox,f'cable.{i}.{end}');index=next((j for j in range(combo.count()) if combo.itemData(j)==pair),-1)
    if index<0:
     errors.append(str((pair,[combo.itemData(j) for j in range(combo.count()) if combo.itemData(j) and combo.itemData(j)[0]==pickup.id])));dialog.reject();return
    combo.setCurrentIndex(index)
  QTest.mouseClick(dialog.findChild(QPushButton,'cable.commit'),Qt.MouseButton.LeftButton)
  if dialog.isVisible():
   errors.extend(label.text() for label in dialog.findChildren(QLabel));dialog.reject()
 QTimer.singleShot(30,assign);click(destination)
 assert len(w.project.cables)==1 and len(w.project.wires)==6,errors[-1:]
 cable=next(iter(w.project.cables.values()));assert len(cable.conductors)==5
 before=analyze(w.project).nets;start=cable.jacket_end
 handle=next(i for i in w.canvas.scene().items() if i.data(2)=='cable_point' and i.data(3)=='jacket_end')
 pos=w.canvas.mapFromScene(handle.sceneBoundingRect().center());QTest.mousePress(view,Qt.MouseButton.LeftButton,pos=pos)
 move_mouse(view,w.canvas.mapFromScene(QPointF(start[0]+10,start[1]+15)));QTest.mouseRelease(view,Qt.MouseButton.LeftButton,pos=pos)
 assert cable.jacket_end!=start and analyze(w.project).nets==before
 w.modes.setCurrentText('3D Layout');QApplication.processEvents();assert any(owner==cable.id for owner,_ in w.viewport.actors.values())
 save(w.project,tmp_path/'acceptance.diyilc');assert load(tmp_path/'acceptance.diyilc')==w.project
 w.set_tool('wire');w.connect_terminal(a);QTest.keyClick(w,Qt.Key.Key_Escape);assert w.pending is None and len(w.project.wires)==6

def test_passive_size_handles_and_body_drag_are_explicit_instance_overrides(gui):
 from diyilc.phase81 import make_phase81_demo
 from diyilc.electrical import analyze
 w=gui;w.replace(make_phase81_demo());w.fit();part=next(c for c in w.project.components.values() if c.passive_leads and w.project.definition_for(c).shape=='resistor');w.select(part.id)
 before=w.project.definitions[part.definition_id].model_dump();nets=analyze(w.project).nets;size=w.project.definition_for(part).dimensions
 handle=next(i for i in w.canvas.scene().items() if i.data(0)==part.id and i.data(2)=='body_size' and i.data(3)==0)
 pos=w.canvas.mapFromScene(handle.sceneBoundingRect().center());view=w.canvas.viewport();QTest.mousePress(view,Qt.MouseButton.LeftButton,pos=pos);move_mouse(view,pos+type(pos)(15,0));QTest.mouseRelease(view,Qt.MouseButton.LeftButton,pos=pos)
 assert part.package_override is not None and w.project.definition_for(part).dimensions!=size
 assert w.project.definitions[part.definition_id].model_dump()==before and analyze(w.project).nets==nets

def test_all_acceptance_components_place_from_catalog_without_holding_mouse(gui):
 from PySide6.QtCore import QPoint
 from PySide6.QtGui import QWheelEvent
 w=gui;w.replace(Project());w.modes.setCurrentText('Split View');QApplication.processEvents();w.canvas.resetTransform();w.canvas.scale(1.5,1.5);w.canvas.centerOn(70,70)
 keys=['strat','production.pickup.traditional_49','production.potentiometer.24_split','production.potentiometer.24_split','production.switch.blade5_open','production.capacitor.disc_12','production.resistor.axial_metal_0p25','production.jack.open_ts']
 positions=[(0,0),(100,0),(0,90),(70,90),(145,90),(20,130),(85,130),(150,150)];view=w.canvas.viewport()
 for index,(key,(x,y)) in enumerate(zip(keys,positions)):
  click_library(w,key);point=w.canvas.mapFromScene(QPointF(x,y));move_mouse(view,point)
  QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=point)
  if w.canvas.tool=='passive':
   end=w.canvas.mapFromScene(QPointF(x+25,y+10));move_mouse(view,end);assert len(w.project.components)==index
   QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=end)
  QApplication.processEvents();assert len(w.project.components)==index+1 and w.selection in w.project.components
  assert w.project.components[w.selection].definition_id==key
 assert len(w.project.model_assets)==6
 click_library(w,keys[0]);QTest.mouseClick(view,Qt.MouseButton.LeftButton,pos=QPoint(-10,-10));assert len(w.project.components)==8
 scale=w.canvas.transform().m11();center=view.rect().center()
 QApplication.sendEvent(view,QWheelEvent(QPointF(center),QPointF(view.mapToGlobal(center)),QPoint(),QPoint(0,120),Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier,Qt.ScrollPhase.NoScrollPhase,False))
 assert w.canvas.transform().m11()>scale
 QTest.keyClick(w,Qt.Key.Key_Escape);assert w.canvas.project is w.project

def test_custom_cable_table_controls_keep_per_conductor_specs(gui):
 import copy
 from PySide6.QtCore import QTimer
 from PySide6.QtWidgets import QTableWidget,QSpinBox,QPushButton
 from diyilc.wire_library import wire_library
 w=gui;issues=[]
 def configure():
  dialog=QApplication.activeModalWidget()
  try:
   dialog.findChild(QSpinBox).setValue(2)
   table=dialog.findChild(QTableWidget,'cable.custom.conductors');assert table.rowCount()==2
   table.cellWidget(0,0).setCurrentText('22');table.item(0,1).setText('#118844')
   table.cellWidget(1,0).setCurrentText('26');table.item(1,1).setText('#2233cc')
   QTest.mouseClick(next(b for b in dialog.findChildren(QPushButton) if b.text()=='Use cable'),Qt.MouseButton.LeftButton)
   if dialog.isVisible():issues.append('Configuration rejected');dialog.reject()
  except Exception as error:issues.append(str(error));dialog.reject()
 QTimer.singleShot(30,configure);item=w.configure_cable(copy.deepcopy(wire_library()['cable.physical.generic.custom']))
 assert not issues and item is not None
 assert item.cable.conductor_count==2 and [s['awg'] for s in item.specs]==[22,26]
 assert [s['color'] for s in item.specs]==['#118844','#2233cc'] and len(wire_library()['cable.physical.generic.custom'].specs)==4
