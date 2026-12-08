"""Native selection, material restoration and per-terminal precision for the twelve new assemblies."""
import pytest
from PySide6.QtWidgets import QApplication,QComboBox,QScrollArea
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from diyilc.desktop import Window
from diyilc.phase82 import registry
from diyilc.model import Project,catalog,Terminal
from diyilc.electrical import analyze

@pytest.mark.parametrize('item',registry()['assets'],ids=lambda r:r['id'])
def test_native_twelve_assets_all_modes_pick_and_rotate(item):
 app=QApplication.instance() or QApplication([]);w=Window();w.show()
 try:
  p=Project();d=catalog()['production82.'+item['id']];part=p.add(d.definition_id,d,0,0);w.replace(p);w.modes.setCurrentText('Split View');app.processEvents();before=analyze(p).nets
  for mode in (0,1,2):
   w.set_render_quality(mode);app.processEvents();assert not w.viewport.import_warnings
   assert len(w.viewport.terminal_actors)==len(d.terminals) and analyze(p).nets==before
   renderer=w.viewport.renderer;camera=renderer.GetActiveCamera();camera.SetPosition(0,0,-200);camera.SetFocalPoint(0,0,0);camera.SetViewUp(0,1,0);camera.ParallelProjectionOn();camera.SetParallelScale(45);renderer.ResetCameraClippingRange();w.viewport.wire_mode=True
   for actor,(owner,pin) in w.viewport.terminal_actors.items():
    actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3];expected=p.endpoint(Terminal(component_id=owner,terminal_id=pin));assert actual==pytest.approx(expected)
    renderer.SetWorldPoint(*expected,1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();picked=w.viewport.pick_terminal(x,y)
    assert picked==Terminal(component_id=owner,terminal_id=pin)
  colors={actor:actor.GetProperty().GetColor() for actor in w.viewport.actors};w.select(part.id);w.select(None)
  assert all(actor.GetProperty().GetColor()==pytest.approx(color) for actor,color in colors.items())
  w.viewport.wire_mode=False;part.place(30,20,90);w.refresh()
  for actor,(owner,pin) in w.viewport.terminal_actors.items():assert actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3]==pytest.approx(p.endpoint(Terminal(component_id=owner,terminal_id=pin)))
 finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

def test_generic_power_package_override_is_explicit_and_keeps_values():
 app=QApplication.instance() or QApplication([]);w=Window();w.show()
 try:
  p=Project();d=catalog()['production82.resistor.carbon_comp_half'];part=p.add(d.definition_id,d,0,0);w.replace(p);w.select(part.id);app.processEvents();original=p.definitions[d.definition_id].model_dump();values=part.properties.copy()
  combo=next(c for c in w.findChildren(QComboBox) if c.findText('One-watt-style')>=0)
  next(a for a in w.findChildren(QScrollArea) if a.isAncestorOf(combo)).ensureWidgetVisible(combo)
  combo.setFocus();QTest.keyClick(combo,Qt.Key.Key_End);app.processEvents()
  assert p.definition_for(part).dimensions==(14.5,5.5,5.5) and part.properties==values
  assert p.definitions[d.definition_id].model_dump()==original
 finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

def test_explicit_pot_shaft_override_does_not_show_wrong_factory_cad():
 app=QApplication.instance() or QApplication([]);w=Window();w.show()
 try:
  p=Project();d=catalog()['production82.potentiometer.bourns_pdb241_gtr02'];part=p.add(d.definition_id,d,0,0);w.replace(p);w.select(part.id)
  w.change_pot_option(part.id,'shaft_type','split')
  assert p.definition_for(part).physical_package.mechanical['shaft_type']=='split'
  assert p.definitions[d.definition_id].physical_package.mechanical['shaft_type']=='solid'
  assert any('explicit mechanical override' in message for message in w.viewport.import_warnings)
 finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()
