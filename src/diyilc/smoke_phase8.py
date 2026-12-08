"""Packaged acceptance gates for every produced CAD asset; no CAD authoring tools imported."""
import json,traceback,sys,hashlib
from pathlib import Path
from importlib.resources import files
from PySide6.QtWidgets import QApplication
from .model import Project,Terminal,catalog,load
from .production_assets import registry,make_phase8_demo
from .electrical import analyze


def run(window,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);checks=[];assets=[]
    try:
        for item in registry()['assets']:
            resource=files('diyilc').joinpath('assets/production/'+item['file']);assert hashlib.sha256(resource.read_bytes()).hexdigest()==item['sha256']
            thumbnail=files('diyilc').joinpath('assets/production/'+item['thumbnail']);assert thumbnail.is_file()
            d=catalog()['production.'+item['id']];p=Project();part=p.add(d.definition_id,d,0,0)
            window.clean=window.project.model_dump_json();window.replace(p);window.modes.setCurrentText('3D Layout');QApplication.processEvents()
            before=analyze(p).nets
            for mode in (0,1,2):
                window.set_render_quality(mode);QApplication.processEvents();assert not window.viewport.import_warnings
                assert analyze(p).nets==before
                assert len(window.viewport.terminal_actors)==len(d.terminals)
                camera=window.viewport.renderer.GetActiveCamera();camera.SetPosition(0,0,-200);camera.SetFocalPoint(0,0,0);camera.SetViewUp(0,1,0);camera.ParallelProjectionOn();camera.SetParallelScale(45);window.viewport.renderer.ResetCameraClippingRange();window.viewport.wire_mode=True
                for actor,(owner,pin) in window.viewport.terminal_actors.items():
                    actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3];expected=p.endpoint(Terminal(component_id=owner,terminal_id=pin));assert all(abs(a-b)<1e-7 for a,b in zip(actual,expected))
                    renderer=window.viewport.renderer;renderer.SetWorldPoint(*expected,1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();hit=window.viewport.pick_terminal(x,y);assert hit and hit.component_id==owner and hit.terminal_id==pin
            window.viewport.wire_mode=False;window.select(part.id);part.place(10,5,45);window.refresh()
            window.path=output.with_name(item['id']+'.diyilc');assert window.save();assert load(window.path).model_dump()==p.model_dump()
            assets.append({'id':item['id'],'glb_present':True,'thumbnail_present':True,'all_quality_modes':True,'individual_terminal_picking':True,'rotation_and_roundtrip':True})
        checks.append('All six CAD GLBs and previews present, load and render in the packaged application')
        checks.append('Every asset retains independent terminal picking and coordinates in ENGINEERING, REALISTIC and INSPECTION')
        checks.append('Every asset supports selection, rotation and portable project save/reload')
        window.clean=window.project.model_dump_json();window.replace(make_phase8_demo());window.set_render_quality(0);window.modes.setCurrentText('Split View');QApplication.processEvents()
        p=window.project;nets=analyze(p).nets
        part=next(c for c in p.components.values() if c.passive_leads);dims=p.definition_for(part).dimensions
        window.position_passive_body(part.id,'25');window.refresh();assert p.definition_for(part).dimensions==dims and analyze(p).nets==nets
        window.placement='production.capacitor.disc_12';window.set_tool('passive');pot=next(c for c in p.components.values() if c.definition_id=='production.potentiometer.24_split')
        window.passive_anchor(Terminal(component_id=pot.id,terminal_id='wiper'));window.preview_passive(Terminal(component_id=pot.id,terminal_id='lug_3'));window.passive_anchor(Terminal(component_id=pot.id,terminal_id='lug_3'))
        assert len(window.project.model_assets)==6
        window.set_tool('select');window.fit();window.viewport.fit(reset=True);QApplication.processEvents();window.viewport.draw()
        from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
        from vtkmodules.vtkIOImage import vtkPNGWriter
        capture=vtkWindowToImageFilter();capture.SetInput(window.viewport.GetRenderWindow());capture.ReadFrontBufferOff();capture.Update();writer=vtkPNGWriter();writer.SetFileName(str(output.with_name(output.stem+'-scene.png')));writer.SetInputConnection(capture.GetOutputPort());writer.Write()
        scalars=capture.GetOutput().GetPointData().GetScalars();assert any(scalars.GetRange(i)[1]-scalars.GetRange(i)[0]>20 for i in range(3))
        checks.append('Wired Split View CAD scene, stretched passive placement and independent body positioning')
        window.path=output.with_name('phase8-cad-demo.diyilc');assert window.save();assert load(window.path).model_dump()==window.project.model_dump()
        legacy=Project.model_validate_json(files('diyilc').joinpath('assets/legacy_phase5.diyilc').read_text(encoding='utf-8'));assert legacy.format_version==8 and legacy.wires
        assert not any(name in sys.modules for name in ('FreeCAD','bpy'))
        checks.append('Actual legacy project migrates; no FreeCAD or Blender runtime dependency')
        result={'success':True,'checks':checks,'assets':assets,'integrated_assets_tested':len(assets),'schema':8};code=0
    except Exception:
        result={'success':False,'checks':checks,'assets':assets,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2),encoding='utf-8');window.clean=window.project.model_dump_json();window.close();QApplication.processEvents();return code
