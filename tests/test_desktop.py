"""Exercise shared desktop state when a native graphics session is available."""

import os
from pathlib import Path
import sys

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("vtkmodules")
if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("Desktop test requires a display server", allow_module_level=True)

from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.model import load, save


def test_split_view_selection_pose_and_save(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = Window()
    window.show()
    try:
        window.modes.setCurrentText("Split View")
        app.processEvents()
        assert window.canvas.isVisible()
        assert window.viewport.isVisible()
        assert window.viewport.started
        assert window.canvas.scene().items()
        key = next(iter(window.project.components))
        part = window.project.components[key]
        wire = next(wire for wire in window.project.wires.values() if wire.source.component_id == key)
        before = window.project.endpoint(wire.source)
        window.viewport.selected.emit(key)
        assert window.selection == key
        window.canvas.selected.emit(key)
        actors = [actor for actor, (owner, _) in window.viewport.actors.items() if owner == key]
        assert actors
        assert all(actor.GetProperty().GetAmbient() == pytest.approx(0.28) for actor in actors)
        window.move(key, 15, 5, True)
        assert window.project.endpoint(wire.source) == pytest.approx((before[0]+15, before[1]+5, before[2]))
        moved_actors = [actor for actor, (owner, _) in window.viewport.actors.items() if owner == key]
        assert moved_actors[0].GetUserMatrix().GetElement(0, 3) == part.position[0]
        window.viewport.projection(True)
        assert window.viewport.renderer.GetActiveCamera().GetParallelProjection()
        path = Path(tmp_path) / "desktop.diyilc"
        save(window.project, path)
        assert load(path) == window.project
    finally:
        window.clean = window.project.model_dump_json()
        window.close()
        app.processEvents()


def test_routed_wire_and_net_highlighting():
    app = QApplication.instance() or QApplication([])
    window = Window()
    try:
        wire = next(iter(window.project.wires.values()))
        window.connect_terminal(wire.source)
        window.add_waypoint(31, 34)
        window.connect_terminal(wire.destination)
        routed = window.project.wires[window.selection]
        assert routed.controls[0][:2] == (30, 35)
        window.select(routed.source.component_id)
        window.trace_terminal((routed.source.component_id, routed.source.terminal_id))
        assert routed.id in window.canvas.trace_wires
        assert routed.id in window.viewport.trace_wires
        window.viewport.terminal_labels(True)
        assert all(label.GetVisibility() for label in window.viewport.labels)
    finally:
        window.clean = window.project.model_dump_json()
        window.close()
        app.processEvents()


def test_grouped_palette_drop_and_lead_drag():
    from PySide6.QtCore import QMimeData, QPointF, Qt
    from PySide6.QtGui import QDropEvent
    from PySide6.QtTest import QTest
    from diyilc.canvas import COMPONENT_MIME

    app = QApplication.instance() or QApplication([])
    window = Window()
    window.show()
    app.processEvents()
    try:
        assert window.parts.topLevelItemCount() > 4
        window.search.setText("ground symbol")
        assert window.parts.topLevelItemCount() == 1
        assert window.parts.topLevelItem(0).text(0) == "Wiring"
        mime = QMimeData()
        mime.setData(COMPONENT_MIME, b"ground-symbol")
        position = window.canvas.mapFromScene(QPointF(85, 95))
        event = QDropEvent(QPointF(position), Qt.DropAction.CopyAction, mime,
                           Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        window.canvas.dropEvent(event)
        assert event.isAccepted()
        assert window.project.components[window.selection].definition_id == "ground-symbol"

        wire = next(iter(window.project.wires.values()))
        start = window.canvas.mapFromScene(QPointF(*window.project.endpoint(wire.source)[:2]))
        end = window.canvas.mapFromScene(QPointF(*window.project.endpoint(wire.destination)[:2]))
        count = len(window.project.wires)
        window.set_tool("wire")
        QTest.mousePress(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(window.canvas.viewport(), end)
        QTest.mouseRelease(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=end)
        assert len(window.project.wires) == count + 1
        assert window.project.wires[window.selection].destination == wire.destination
        window.set_wire_gauge(window.selection, -3)
        edited = window.project.wires[window.selection]
        assert edited.awg == -3
        assert edited.insulation_mm >= edited.conductor_mm
    finally:
        window.clean = window.project.model_dump_json()
        window.close()
        app.processEvents()

def test_phase4_terminal_picking_resize_and_shared_geometry(tmp_path):
    from diyilc.phase4 import POT_ID, make_phase4_demo
    from diyilc.model import Terminal
    from diyilc.viewport import solid
    app = QApplication.instance() or QApplication([])
    window = Window()
    window.show()
    try:
        window.replace(make_phase4_demo())
        window.modes.setCurrentText('Split View')
        app.processEvents()
        pot = next(p for p in window.project.components.values() if p.definition_id == POT_ID)
        window.select(pot.id)
        before = pot.properties.copy()
        window.change_pot_size(pot.id,16)
        assert pot.properties == before
        assert window.project.definition_for(pot).dimensions[:2] == (16,16)
        endpoint = Terminal(component_id=pot.id,terminal_id='wiper')
        assert window.project.endpoint(endpoint)[1] == pot.position[1]+11
        actor = next(a for a,t in window.viewport.terminal_actors.items() if t==(pot.id,'wiper'))
        local = (*actor.GetPosition(),1)
        world = actor.GetUserMatrix().MultiplyPoint(local)
        assert world[:3] == pytest.approx(window.project.endpoint(endpoint))
        window.update_pot(pot.id,'shaft_length_mm',20)
        window.change_taper(pot.id,'reverse_audio')
        assert pot.properties['taper']=='reverse_audio'
        window.show_terminal_labels(True)
        assert window.canvas.labels_visible
        switch = next(p for p in window.project.components.values() if p.definition_id=='switch.blade.5way.oak_grigsby_super')
        camera=window.viewport.renderer.GetActiveCamera()
        camera.SetPosition(switch.position[0],switch.position[1],250)
        camera.SetFocalPoint(*switch.position)
        camera.SetViewUp(0,1,0)
        camera.ParallelProjectionOn(); camera.SetParallelScale(32)
        window.viewport.renderer.ResetCameraClippingRange()
        window.viewport.draw()
        selected = []
        window.viewport.terminal.connect(lambda t:selected.append(t))
        window.set_tool('wire')
        for terminal_id in window.project.definition_for(switch).terminals:
            point=window.project.endpoint(Terminal(component_id=switch.id,terminal_id=terminal_id))
            renderer=window.viewport.renderer
            renderer.SetWorldPoint(*point,1); renderer.WorldToDisplay()
            x,y,_=renderer.GetDisplayPoint()
            assert window.viewport.picker.Pick(x,y,0,renderer)
            picked=window.viewport.picker.GetActor()
            assert window.viewport.terminal_actors.get(picked)==(switch.id,terminal_id)
        # Exercise the actual release handler and connected wire creation with two visible lugs.
        for terminal_id in ('pole_a_common','pole_a_throw_1'):
            point=window.project.endpoint(Terminal(component_id=switch.id,terminal_id=terminal_id))
            renderer.SetWorldPoint(*point,1); renderer.WorldToDisplay()
            x,y,_=renderer.GetDisplayPoint()
            x,y=round(x),round(y)
            window.viewport.interactor.SetEventPosition(x,y)
            window.viewport.press_point=(x,y)
            window.viewport.release(window.viewport.style,None)
        assert [t.terminal_id for t in selected]==['pole_a_common','pole_a_throw_1']
        new_wire=window.project.wires[window.selection]
        assert new_wire.source.terminal_id=='pole_a_common'
        assert new_wire.destination.terminal_id=='pole_a_throw_1'
        path=tmp_path/'phase4-gui.diyilc'
        save(window.project,path)
        assert load(path)==window.project
        a=solid('beveled_box',(0,0,0),(40,17,14))
        b=solid('beveled_box',(10,0,0),(40,17,14))
        assert a.GetMapper() is b.GetMapper()
        assert a.GetMapper().GetInput().GetNumberOfCells() < 100
        assert a.GetMapper().GetInput().GetPointData().GetNormals() is not None
    finally:
        window.clean=window.project.model_dump_json()
        window.close()
        app.processEvents()

def test_phase5_library_preview_evidence_filters_and_wire_styles(tmp_path):
    from diyilc.phase5 import make_phase5_demo
    app=QApplication.instance() or QApplication([])
    window=Window();window.show()
    try:
        window.replace(make_phase5_demo())
        window.modes.setCurrentText('Split View');app.processEvents()
        window.search.setText('DP100')
        assert window.parts.topLevelItemCount()==1
        manufacturer=window.library_filters['manufacturer']
        manufacturer.setCurrentIndex(manufacturer.findData('manufacturer.dimarzio'))
        window.search.setText('')
        assert window.parts.topLevelItemCount()==1
        category=window.parts.topLevelItem(0)
        leaf=category.child(0).child(0)
        window.parts.setCurrentItem(leaf);app.processEvents()
        assert window.library_preview.scene().items()
        assert 'PROVISIONAL' in window.preview_caption.text()
        assert window.viewport.GetRenderWindow().GetSize()[0]>=250
        jack=next(p for p in window.project.components.values() if p.definition_id=='output_jack.neutrik.nmj6hcd2')
        pin_items=[item for terminal,point,item in window.canvas.anchor_items if terminal.component_id==jack.id]
        assert len(pin_items)==6 and all(item.rect().width()==pytest.approx(1.2) for item in pin_items)
        wire=next(iter(window.project.wires.values()))
        window.select(wire.id)
        before=(wire.source.model_dump(),wire.destination.model_dump())
        window.set_wire_attribute(wire.id,'stripe_type','spiral')
        window.set_wire_attribute(wire.id,'diagram_style','dashed')
        wire=window.project.wires[wire.id]
        assert before==(wire.source.model_dump(),wire.destination.model_dump())
        assert {color for actor,(key,color) in window.viewport.actors.items() if key==wire.id}=={wire.color,wire.stripe_color}
        path=tmp_path/'phase5-ui.diyilc';save(window.project,path);assert load(path)==window.project
    finally:
        window.clean=window.project.model_dump_json();window.close();app.processEvents()


def test_phase5_native_wire_drag_cancel_route_handle_and_endpoint_reassignment():
    from PySide6.QtCore import Qt,QPointF
    from PySide6.QtTest import QTest
    from diyilc.model import Project,Terminal,catalog
    app=QApplication.instance() or QApplication([])
    window=Window();window.show()
    try:
        project=Project();d=catalog()['pot.standard.single_gang']
        a=project.add(d.definition_id,d,0,0);b=project.add(d.definition_id,d,60,0)
        window.replace(project);window.canvas.fit();app.processEvents()
        start=Terminal(component_id=a.id,terminal_id='wiper')
        end=Terminal(component_id=b.id,terminal_id='wiper')
        window.set_tool('wire')
        p1=window.canvas.mapFromScene(QPointF(*project.endpoint(start)[:2]));p2=window.canvas.mapFromScene(QPointF(*project.endpoint(end)[:2]))
        QTest.mousePress(window.canvas.viewport(),Qt.MouseButton.LeftButton,pos=p1)
        QTest.mouseMove(window.canvas.viewport(),p2)
        assert window.canvas.lead_preview is not None
        assert window.canvas.hover_anchor[0]==end
        QTest.mouseRelease(window.canvas.viewport(),Qt.MouseButton.LeftButton,pos=p2)
        assert len(project.wires)==1
        wire=project.wires[window.selection]
        assert wire.source==start and wire.destination==end
        window.set_tool('wire');window.connect_terminal(start)
        QTest.keyClick(window,Qt.Key.Key_Escape);app.processEvents()
        assert window.pending is None and window.route_controls==[]
        wire.controls=[(30,20,3)]
        window.select(wire.id);window.canvas.fit();app.processEvents()
        point=window.canvas.mapFromScene(QPointF(30,20));target=window.canvas.mapFromScene(QPointF(40,30))
        QTest.mousePress(window.canvas.viewport(),Qt.MouseButton.LeftButton,pos=point)
        QTest.mouseMove(window.canvas.viewport(),target)
        QTest.mouseRelease(window.canvas.viewport(),Qt.MouseButton.LeftButton,pos=target)
        assert wire.controls==[(40,30,3)]
        assert wire.source==start and wire.destination==end
        window.canvas.fit();app.processEvents()
        first=window.canvas.mapFromScene(QPointF(*project.endpoint(start)[:2]))
        replacement=Terminal(component_id=a.id,terminal_id='lug_1')
        last=window.canvas.mapFromScene(QPointF(*project.endpoint(replacement)[:2]))
        QTest.mousePress(window.canvas.viewport(),Qt.MouseButton.LeftButton,pos=first)
        QTest.mouseMove(window.canvas.viewport(),last)
        QTest.mouseRelease(window.canvas.viewport(),Qt.MouseButton.LeftButton,pos=last)
        assert project.wires[wire.id].source==replacement
        assert project.wires[wire.id].controls==[(40,30,3)]
    finally:
        window.clean=window.project.model_dump_json();window.close();app.processEvents()


def test_phase5_vtk_drag_from_terminal_creates_one_connection():
    from diyilc.model import Project,Terminal,catalog
    app=QApplication.instance() or QApplication([])
    window=Window();window.show()
    try:
        project=Project();d=catalog()['switch.blade.5way.oak_grigsby_super'];part=project.add(d.definition_id,d,0,0)
        window.replace(project);window.modes.setCurrentText('3D Layout');app.processEvents()
        camera=window.viewport.renderer.GetActiveCamera();camera.SetPosition(0,0,250);camera.SetFocalPoint(0,0,0);camera.SetViewUp(0,1,0)
        camera.ParallelProjectionOn();camera.SetParallelScale(40);window.viewport.renderer.ResetCameraClippingRange();window.viewport.draw()
        window.set_tool('wire')
        def screen(terminal_id):
            p=project.endpoint(Terminal(component_id=part.id,terminal_id=terminal_id))
            renderer=window.viewport.renderer;renderer.SetWorldPoint(*p,1);renderer.WorldToDisplay()
            x,y,_=renderer.GetDisplayPoint();return round(x),round(y)
        window.viewport.interactor.SetEventPosition(*screen('pole_a_common'))
        window.viewport.press(window.viewport.style,None)
        assert window.pending.terminal_id=='pole_a_common'
        window.viewport.interactor.SetEventPosition(*screen('pole_b_common'))
        window.viewport.motion(window.viewport.style,None)
        assert window.viewport.wire_preview is not None
        window.viewport.release(window.viewport.style,None)
        assert len(project.wires)==1
        wire=next(iter(project.wires.values()))
        assert wire.source.terminal_id=='pole_a_common' and wire.destination.terminal_id=='pole_b_common'
        assert window.pending is None and window.viewport.wire_preview is None
    finally:
        window.clean=window.project.model_dump_json();window.close();app.processEvents()

def test_phase6_native_fields_labels_and_cable_dialog():
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QComboBox,QDialog,QPushButton
    from diyilc.phase6 import make_phase6_demo
    app=QApplication.instance() or QApplication([]);window=Window();window.show()
    try:
        window.replace(make_phase6_demo());window.modes.setCurrentText('Split View');app.processEvents()
        wire=next(iter(window.project.wires.values()));window.select(wire.id)
        before=(wire.source.model_copy(),wire.destination.model_copy())
        window.set_wire_attribute(wire.id,'display_thickness_mm',3)
        window.set_wire_attribute(wire.id,'custom_conductor_mm',.6)
        window.set_wire_attribute(wire.id,'insulation_material','PTFE')
        wire=window.project.wires[wire.id]
        assert (wire.source,wire.destination)==before and wire.conductor_mm==.6
        assert any(getattr(item,'text',lambda:None)()==wire.label for item in window.canvas.scene().items())
        assert any(getattr(actor,'GetInput',lambda:None)()==wire.label for actor in window.viewport.renderer.GetViewProps())
        def assign_cable():
            dialog=next(d for d in window.findChildren(QDialog) if d.isVisible())
            combos=dialog.findChildren(QComboBox);combos[0].setCurrentText('two_conductor_shielded')
            combos=dialog.findChildren(QComboBox)
            for i,combo in enumerate(combos[1:]):combo.setCurrentIndex(i+1)
            next(b for b in dialog.findChildren(QPushButton) if b.text()=='Create cable').click()
            if dialog.isVisible():dialog.reject()
        QTimer.singleShot(0,assign_cable);window.create_cable_dialog()
        assert len(window.project.cables)==2
        window.project.check_references()
    finally:
        window.clean=window.project.model_dump_json();window.close();app.processEvents()
@pytest.mark.parametrize('gesture',['click_click','drag_release'])
def test_passive_native_placement_undo_and_escape(gesture,tmp_path):
    from PySide6.QtCore import Qt,QPointF
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QTreeWidgetItemIterator
    from diyilc.model import Project,Terminal,catalog
    from diyilc.electrical import analyze
    app=QApplication.instance() or QApplication([]);window=Window();window.show()
    try:
        p=Project();d=catalog()['pot.standard.single_gang'];a=p.add(d.definition_id,d,0,0);b=p.add(d.definition_id,d,70,0)
        window.replace(p);window.modes.setCurrentText('Split View');window.fit();app.processEvents()
        window.library_filters['catalog'].setCurrentIndex(2)
        window.search.setText('MKS2C022201A00');it=QTreeWidgetItemIterator(window.parts);item=None
        while it.value():
            if it.value().data(0,Qt.ItemDataRole.UserRole)=='capacitor.wima.mks2c022201a00':item=it.value();break
            it+=1
        assert item is not None
        window.begin_place(item);assert window.canvas.tool=='passive'
        first=Terminal(component_id=a.id,terminal_id='wiper');second=Terminal(component_id=b.id,terminal_id='wiper')
        p1=window.canvas.mapFromScene(QPointF(*p.endpoint(first)[:2]));p2=window.canvas.mapFromScene(QPointF(*p.endpoint(second)[:2]))
        viewport=window.canvas.viewport()
        if gesture=='click_click':
            QTest.mouseClick(viewport,Qt.MouseButton.LeftButton,pos=p1)
            from PySide6.QtCore import QEvent
            from PySide6.QtGui import QMouseEvent
            QApplication.sendEvent(viewport,QMouseEvent(QEvent.Type.MouseMove,QPointF(p2),QPointF(viewport.mapToGlobal(p2)),Qt.MouseButton.NoButton,Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier))
            app.processEvents()
            assert len(window.project.components)==2 and len(window.canvas.project.components)==3
            preview=next(p for p in window.canvas.project.components.values() if p.passive_leads)
            for pin in preview.passive_leads:
                anchor=window.canvas.project.endpoint(Terminal(component_id=preview.id,terminal_id=pin))
                hit=window.canvas.terminal_at(window.canvas.mapFromScene(QPointF(*anchor[:2])))
                assert hit is None or hit[0].component_id!=preview.id
            QTest.mouseClick(viewport,Qt.MouseButton.LeftButton,pos=p2)
        else:
            QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=p1);QTest.mouseMove(viewport,p2)
            QTest.mouseRelease(viewport,Qt.MouseButton.LeftButton,pos=p2)
        app.processEvents();part=window.project.components[window.selection]
        assert len(part.passive_leads)==2 and not window.project.wires
        assert [lead.attachment for lead in part.passive_leads.values()]==[first,second]
        assert window.project.definition_for(part).dimensions==(7.2,2.5,6.5)
        assert len([actor for actor,(owner,_) in window.viewport.actors.items() if owner==part.id])>=3
        before=window.project.model_dump();window.restore(window.history,window.future);assert len(window.project.components)==2
        window.restore(window.future,window.history);assert window.project.model_dump()==before
        pin=next(iter(part.passive_leads));window.add_lead_bend(part.id,pin)
        window.move_lead_bend(part.id,pin,0,20,20,True)
        window.reassign_passive_lead(part.id,pin,Terminal(component_id=b.id,terminal_id='case_ground'))
        assert window.project.components[part.id].passive_leads[pin].controls[0][:2]==(20,20)
        save(window.project,tmp_path/'native.diyilc');assert load(tmp_path/'native.diyilc')==window.project
        window.placement='capacitor.wima.mks2c022201a00';window.set_tool('passive');window.passive_anchor(first);window.preview_passive(second)
        QTest.keyClick(window,Qt.Key.Key_Escape);app.processEvents()
        assert window.passive_start is None and window.canvas.tool=='select'
        assert window.canvas.project is window.project and len(window.project.components)==3
    finally:
        window.clean=window.project.model_dump_json();window.close();app.processEvents()

def test_phase7_native_materials_hybrid_import_cache_and_terminal_anchors(tmp_path):
    from diyilc.phase7 import make_phase7_demo
    from diyilc.model import Terminal
    from diyilc.model_assets import asset_from_file
    from diyilc.electrical import analyze
    app=QApplication.instance() or QApplication([]);window=Window();window.show()
    try:
        window.replace(make_phase7_demo());window.modes.setCurrentText('Split View');app.processEvents()
        part=next(c for c in window.project.components.values() if c.passive_leads)
        original=window.project.definition_for(part).model_dump();nets=analyze(window.project).nets
        part.model_asset=asset_from_file(Path(__file__).parent/'fixtures/phase7_authored_body.gltf',mode='replace_body')
        window.refresh();assert not window.viewport.import_warnings
        for actor,(owner,pin) in window.viewport.terminal_actors.items():
            actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3]
            assert actual==pytest.approx(window.project.endpoint(Terminal(component_id=owner,terminal_id=pin)))
        actors={a for a,(owner,color) in window.viewport.actors.items() if owner==part.id}
        window.refresh();assert actors=={a for a,(owner,color) in window.viewport.actors.items() if owner==part.id}
        other=next(c for c in window.project.components.values() if c.id!=part.id and not c.passive_leads)
        other_actors={a for a,(owner,color) in window.viewport.actors.items() if owner==other.id}
        window.position_passive_body(part.id,'20');window.refresh()
        assert other_actors=={a for a,(owner,color) in window.viewport.actors.items() if owner==other.id}
        window.set_solder(True);assert len(window.viewport.terminal_actors)==sum(len(window.project.definition_for(c).terminals) for c in window.project.components.values())
        window.set_render_quality(1);assert window.viewport.render_quality=='simplified'
        assert analyze(window.project).nets==nets
        assert window.project.definitions[part.definition_id].model_dump()==original
        path=tmp_path/'phase7-native.diyilc';save(window.project,path);assert load(path).model_dump()==window.project.model_dump()
    finally:
        window.clean=window.project.model_dump_json();window.close();app.processEvents()

def test_phase8_catalog_thumbnail_and_model_inspection_dialog():
    from PySide6.QtCore import QTimer,Qt
    from PySide6.QtWidgets import QDialog,QTreeWidgetItemIterator
    app=QApplication.instance() or QApplication([]);w=Window();w.show()
    try:
        w.search.setText('production.potentiometer.24_split');it=QTreeWidgetItemIterator(w.parts);item=None
        while it.value():
            if it.value().data(0,Qt.ItemDataRole.UserRole)=='production.potentiometer.24_split':item=it.value();break
            it+=1
        assert item is not None;w.parts.setCurrentItem(item);app.processEvents()
        assert w.asset_thumbnail.isVisible() and not w.asset_thumbnail.pixmap().isNull()
        def close_dialog():
            dialog=QApplication.activeModalWidget();assert isinstance(dialog,QDialog);dialog.accept()
        QTimer.singleShot(100,close_dialog);w.inspect_library_model()
    finally:
        w.clean=w.project.model_dump_json();w.close();app.processEvents()
