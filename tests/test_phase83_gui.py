"""Native renderer picking and inspector camera/label behavior."""
import pytest
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.inspector3d import ComponentInspector
from diyilc.phase83 import registry
from diyilc.model import Project,catalog,Terminal
from diyilc.electrical import analyze

@pytest.mark.parametrize('key',[r['definition_id'] for r in __import__('diyilc.phase83_specs',fromlist=['recipes']).recipes()])
def test_native_modes_pick_actual_solder_geometry(key):
    app=QApplication.instance() or QApplication([]);w=Window();w.show();p=Project();d=catalog()[key];part=p.add(key,d,0,0);w.replace(p);w.modes.setCurrentText('3D Layout');app.processEvents();nets=analyze(p).nets
    try:
        for mode in (0,1,2):
            w.set_render_quality(mode);app.processEvents();assert not w.viewport.import_warnings
            assert len(w.viewport.terminal_actors)==len(d.terminals)
            renderer=w.viewport.renderer;cam=renderer.GetActiveCamera();cam.SetPosition(0,0,-200);cam.SetFocalPoint(0,0,0);cam.SetViewUp(0,1,0);cam.ParallelProjectionOn();cam.SetParallelScale(90);renderer.ResetCameraClippingRange();w.viewport.wire_mode=True
            for actor,(owner,pin) in w.viewport.terminal_actors.items():
                endpoint=p.endpoint(Terminal(component_id=owner,terminal_id=pin));actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3];assert actual==pytest.approx(endpoint)
                renderer.SetWorldPoint(*endpoint,1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();assert w.viewport.pick_terminal(x,y)==Terminal(component_id=owner,terminal_id=pin)
            assert analyze(p).nets==nets
        part.place(20,10,90);w.refresh();assert analyze(p).nets==nets
    finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

def test_inspector_camera_presets_labels_and_selection():
    app=QApplication.instance() or QApplication([]);d=catalog()['production83.pickup.tv_classic_neck'];dialog=ComponentInspector(d);dialog.show();app.processEvents()
    try:
        for name in ('Front','Rear','Top','Bottom','Perspective'):
            dialog.view(name);app.processEvents();assert dialog.viewport.renderer.GetActiveCamera().GetParallelProjection()==(name!='Perspective')
        for angle in range(12):dialog.viewport.renderer.GetActiveCamera().Azimuth(30);dialog.viewport.draw()
        cam=dialog.viewport.renderer.GetActiveCamera()
        for zoom in (.4,2.5):cam.Zoom(zoom);dialog.viewport.draw();assert any(label.GetDisplayOffset()!=(0,0) for label in dialog.viewport.labels if label.GetObjectName()=='terminal_label')
        dialog.labels.setChecked(False);assert not any(label.GetVisibility() for label in dialog.viewport.labels)
        dialog.labels.setChecked(True)
        for mode in range(3):dialog.quality.setCurrentIndex(mode);app.processEvents();assert not dialog.viewport.import_warnings
        assert 'mm' in dialog.info.text() and 'PARTIAL' in dialog.info.text()
    finally:dialog.close();dialog.viewport.Finalize();app.processEvents()
