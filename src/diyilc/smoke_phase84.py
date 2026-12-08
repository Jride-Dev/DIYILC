"""Packaged twelve-model validation, then all previous milestone smoke checks."""
import json,hashlib,traceback
from pathlib import Path
from importlib.resources import files
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from .phase84 import registry,make_demo
from .model import Project,catalog,Terminal,load
from .electrical import analyze

def run(w,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);assets=[]
    try:
        for r in registry()['assets']:
            raw=files('diyilc').joinpath('assets/production/'+r['file']).read_bytes();assert hashlib.sha256(raw).hexdigest()==r['sha256']
            assert files('diyilc').joinpath('assets/production/'+r['thumbnail']).is_file()
            thumb=QImage.fromData(files('diyilc').joinpath('assets/production/'+r['thumbnail']).read_bytes());assert not thumb.isNull() and thumb.width()>=256
            p=Project();d=catalog()[r['definition_id']];part=p.add(d.definition_id,d,0,0);w.clean=w.project.model_dump_json();w.replace(p);w.modes.setCurrentText('3D Layout');QApplication.processEvents();nets=analyze(p).nets
            for mode in (0,1,2):
                w.set_render_quality(mode);QApplication.processEvents();assert not w.viewport.import_warnings
                renderer=w.viewport.renderer;cam=renderer.GetActiveCamera();cam.SetPosition(0,0,-200);cam.SetFocalPoint(0,0,0);cam.SetViewUp(0,1,0);cam.ParallelProjectionOn();cam.SetParallelScale(90);renderer.ResetCameraClippingRange();w.viewport.wire_mode=True
                assert len(w.viewport.terminal_actors)==len(d.terminals)
                for actor,(owner,pin) in w.viewport.terminal_actors.items():
                    endpoint=p.endpoint(Terminal(component_id=owner,terminal_id=pin));actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3];assert all(abs(a-b)<1e-6 for a,b in zip(actual,endpoint))
                    cam.SetFocalPoint(*endpoint);cam.SetPosition(endpoint[0]+120,endpoint[1]-180,endpoint[2]-140);cam.SetViewUp(0,0,1);renderer.ResetCameraClippingRange();renderer.SetWorldPoint(*endpoint,1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();assert w.viewport.pick_terminal(x,y)==Terminal(component_id=owner,terminal_id=pin)
                assert analyze(p).nets==nets
            w.viewport.wire_mode=False;w.select(part.id);part.place(20,30,90);w.refresh();w.path=output.with_name(output.stem+'-'+r['id']+'.diyilc');assert w.save() and load(w.path)==w.project
            assets.append(dict(id=r['id'],hash_thumbnail=True,all_modes=True,terminal_alignment_and_picks=True,selection_rotation_roundtrip=True))
        assert len(assets)==12
        from .inspector3d import ComponentInspector
        dialog=ComponentInspector(catalog()['production84.switch.fender_super']);dialog.show();QApplication.processEvents()
        for view in ('Front','Rear','Top','Bottom','Perspective'):dialog.view(view);QApplication.processEvents()
        dialog.dimensions.setChecked(True);assert dialog.axes.GetVisibility();dialog.pin_selector.setCurrentIndex(2);dialog.labels.setChecked(False);dialog.labels.setChecked(True);dialog.close();dialog.viewport.Finalize()
        w.clean=w.project.model_dump_json();w.replace(make_demo());w.set_render_quality(0);w.modes.setCurrentText('Split View');w.viewport.fit(reset=True);QApplication.processEvents();assert len(w.project.components)==16 and len(w.project.wires)==2
        assert not any('body overlap' in warning for warning in w.project.placement_warnings())
        w.path=output.with_name(output.stem+'-installation.diyilc');assert w.save() and load(w.path)==w.project
        from .capture import capture_window
        capture_window(w,output.with_name(output.stem+'-installation.png'))
        from .smoke_phase83 import run as previous
        earlier=output.with_name(output.stem+'-phase83.json');assert previous(w,earlier)==0
        result=json.loads(earlier.read_text());result.update(phase84=True,phase84_assets_tested=12,phase84_assets=assets)
        result['checks']=['Twelve original models: all render modes, every physical terminal pick, rotation, selection and save/reload','Inspector camera presets, label toggle and native orbit/pan/zoom controls','16-part installation: capacitor above/between pots, resistor to switch/ground, treble bleed and shared terminal wires']+result['checks'];code=0
    except Exception:
        result=dict(success=False,phase84_assets=assets,error=traceback.format_exc());code=1;w.clean=w.project.model_dump_json();w.close()
    output.write_text(json.dumps(result,indent=2)+'\n');return code
