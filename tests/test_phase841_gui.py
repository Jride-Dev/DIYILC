import pytest
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.pickup_cable_exercise import exercise

@pytest.mark.parametrize('mode',[0,1,2])
def test_native_3d_routes_disconnect_reconnect_and_breakout(mode):
    from PySide6.QtCore import Qt,QPointF
    from PySide6.QtTest import QTest
    from diyilc.pickup_cable_exercise import place_demo,create_from_context,route,button,motion
    from diyilc.model import Terminal
    from diyilc.electrical import analyze
    app=QApplication.instance() or QApplication([]);w=Window();w.show();app.processEvents()
    try:
        pickup,pot,*_=place_demo(w)
        w.modes.setCurrentText('3D Layout');w.set_render_quality(mode);app.processEvents();r=w.viewport.renderer;cam=r.GetActiveCamera();cam.SetPosition(60,-170,180);cam.SetFocalPoint(60,-40,5);cam.SetViewUp(0,0,1);cam.ParallelProjectionOn();cam.SetParallelScale(110);r.ResetCameraClippingRange();w.viewport.draw()
        c=create_from_context(w,pickup,'3D');key=c.conductor_wire_ids[0]
        target=Terminal(component_id=pot.id,terminal_id='wiper');route(w,key,target,'3D');assert not analyze(w.project).invalid_endpoints
        button(w,'cable.disconnect.'+key);assert w.project.wires[key].destination is None
        route(w,key,Terminal(component_id=pot.id,terminal_id='lug_1'),'3D')
        before=analyze(w.project).nets;button(w,'cable.move_breakout');pos=w.viewport.rect().center();motion(w.viewport,pos);QTest.mouseClick(w.viewport,Qt.MouseButton.LeftButton,pos=pos);app.processEvents();assert w.routing_breakout is None and analyze(w.project).nets==before
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

def test_generic_source_assignment_uses_real_combo_keyboard():
    from PySide6.QtWidgets import QComboBox
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from diyilc.model import Project,catalog,Terminal
    from diyilc.pickup_cable_exercise import create_from_context
    app=QApplication.instance() or QApplication([]);w=Window();w.show();p=Project();d=catalog()['humbucker'];a=p.add('humbucker',d,0,0);w.replace(p);app.processEvents()
    try:
        c=create_from_context(w,a);key=c.conductor_wire_ids[0];combo=w.findChild(QComboBox,'wire.endpoint.source.'+key);assert combo is not None
        app.processEvents();index=next(i for i in range(combo.count()) if combo.itemData(i) and tuple(combo.itemData(i))==(a.id,'a_start'));assert index>0
        QTest.keyClick(combo,Qt.Key.Key_Down);app.processEvents()
        assert w.project.wires[key].source==Terminal(component_id=a.id,terminal_id='a_start')
        assert w.project.wires[key].destination is None
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

def test_saved_cable_can_be_closed_reopened_and_rerouted_through_gui(tmp_path):
    from diyilc.pickup_cable_exercise import exercise,open_with_gui,route
    from diyilc.model import Terminal
    app=QApplication.instance() or QApplication([]);first=Window();first.show();app.processEvents();path=tmp_path/'reopen.diyilc'
    try:exercise(first,'series',path);before=first.project.model_dump()
    finally:first.clean=first.project.model_dump_json();first.close();app.processEvents()
    w=Window();w.show();app.processEvents()
    try:
        p=open_with_gui(w,path);assert p.model_dump()==before
        c=next(iter(p.cables.values()));key=c.conductor_wire_ids[0];w.select(c.id);pot=next(a for a in p.components.values() if p.definition_for(a).shape=='pot');route(w,key,Terminal(component_id=pot.id,terminal_id='wiper'))
        assert w.project.cables[c.id].conductors==c.conductors
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

@pytest.mark.parametrize('scheme',['series','parallel','split'])
def test_real_qt_pickup_context_and_individual_routes(scheme,tmp_path):
    app=QApplication.instance() or QApplication([]);w=Window();w.show();app.processEvents()
    try:assert exercise(w,scheme,tmp_path/(scheme+'.diyilc'))['roundtrip']
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()
