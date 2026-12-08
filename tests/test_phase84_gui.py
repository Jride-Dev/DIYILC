"""Actual VTK picking in three modes and dense-terminal inspection."""
import pytest
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.inspector3d import ComponentInspector
from diyilc.model import Project,Terminal,catalog
from diyilc.phase84 import registry
from diyilc.electrical import analyze

@pytest.mark.parametrize('row',registry()['assets'],ids=lambda r:r['id'])
def test_every_terminal_pick_and_rotation_in_all_modes(row):
    app=QApplication.instance() or QApplication([]);w=Window();w.show();p=Project();d=catalog()[row['definition_id']];a=p.add(d.definition_id,d,0,0);w.replace(p);w.modes.setCurrentText('3D Layout');app.processEvents();nets=analyze(p).nets
    try:
        for mode in (0,1,2):
            w.set_render_quality(mode);app.processEvents();assert not w.viewport.import_warnings
            assert len(w.viewport.terminal_actors)==len(d.terminals)
            renderer=w.viewport.renderer;camera=renderer.GetActiveCamera();camera.ParallelProjectionOn();camera.SetParallelScale(75);w.viewport.wire_mode=True
            for actor,(owner,pin) in w.viewport.terminal_actors.items():
                end=p.endpoint(Terminal(component_id=owner,terminal_id=pin))
                # Aim normal to each terminal from an oblique direction to avoid projected coincident rows.
                camera.SetFocalPoint(*end);camera.SetPosition(end[0]+120,end[1]-180,end[2]-140);camera.SetViewUp(0,0,1);renderer.ResetCameraClippingRange()
                actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3];assert actual==pytest.approx(end)
                renderer.SetWorldPoint(*end,1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();assert w.viewport.pick_terminal(x,y)==Terminal(component_id=owner,terminal_id=pin)
            assert analyze(p).nets==nets
        a.place(20,30,90);w.refresh();assert analyze(p).nets==nets
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

def test_dense_inspector_labels_highlight_and_dimensions_do_not_move_anchors():
    app=QApplication.instance() or QApplication([]);d=catalog()['production84.switch.fender_super'];dialog=ComponentInspector(d);dialog.resize(640,640);dialog.show();app.processEvents();before=d.terminals.copy()
    try:
        assert dialog.width()<=640 and dialog.viewport.height()>=400
        for view in ('Front','Rear','Top','Bottom','Perspective'):
            dialog.view(view);dialog.viewport.layout_terminal_labels();assert len(dialog.viewport.labels)==24
            positions=[]
            for label in dialog.viewport.labels:
                r=dialog.viewport.renderer;r.SetWorldPoint(*label.GetPosition(),1);r.WorldToDisplay();x,y,_=r.GetDisplayPoint();dx,dy=label.GetDisplayOffset();positions.append((x+dx,y+dy))
            assert all(abs(a[0]-b[0])>50 or abs(a[1]-b[1])>=16 for i,a in enumerate(positions) for b in positions[i+1:])
        dialog.dimensions.setChecked(True);assert dialog.axes.GetVisibility()
        for mode in range(3):
            dialog.quality.setCurrentIndex(mode);dialog.pin_selector.setCurrentIndex(2);dialog.select_pin(dialog.pin_selector.currentData())
            assert any(a.GetProperty().GetColor()==pytest.approx((.22,.9,.78)) for a in dialog.viewport.terminal_actors)
        assert d.terminals==before
    finally:dialog.close();dialog.viewport.Finalize();app.processEvents()
