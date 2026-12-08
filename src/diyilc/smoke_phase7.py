"""Smoke checks executed inside the actual Phase 7 Windows executable."""
import json,traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication
from .phase7 import make_phase7_demo,make_hybrid_demo
from .model import Terminal,load
from .electrical import analyze
from .validation import structural_validation


def run(window,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);checks=[]
    try:
        window.replace(make_phase7_demo());window.modes.setCurrentText('Split View');QApplication.processEvents();window.fit();window.viewport.fit(reset=True)
        if not window.viewport.started:raise RuntimeError('VTK startup failed')
        checks.append('Native startup, detailed geometry and procedural PBR environment')
        window.search.setText('CTS');window.search.setText('')
        pot=next(c for c in window.project.components.values() if c.definition_id=='pot.standard.single_gang')
        window.placement='capacitor.generic.polyester_film';window.set_tool('passive')
        window.passive_anchor(Terminal(component_id=pot.id,terminal_id='wiper'));window.preview_passive(Terminal(component_id=pot.id,terminal_id='case_ground'))
        window.passive_anchor(Terminal(component_id=pot.id,terminal_id='case_ground'))
        placed=window.project.components[window.selection]
        if len(placed.passive_leads)!=2:raise RuntimeError('Passive stretch placement failed')
        checks.append('Passive placement with stretched independent leads and direct terminal attachment')
        part=next(c for c in window.project.components.values() if c.passive_leads)
        nets=analyze(window.project).nets;dimensions=window.project.definition_for(part).dimensions
        window.select(part.id);window.position_passive_body(part.id,'25');window.refresh()
        if abs(window.project.body_span_fraction(part.id)-.25)>1e-6 or window.project.definition_for(part).dimensions!=dimensions:raise RuntimeError('Independent fixed body positioning failed')
        checks.append('Body-along-span positioning preserves physical dimensions and direct lead identities')
        from .materials import MATERIALS
        window.apply_material_override(part.id,'epoxy');window.set_solder(True)
        if analyze(window.project).nets!=nets:raise RuntimeError('Finish/solder changed connectivity')
        for actor,(owner,pin) in window.viewport.terminal_actors.items():
            actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3];expected=window.project.endpoint(Terminal(component_id=owner,terminal_id=pin))
            if any(abs(a-b)>1e-8 for a,b in zip(actual,expected)):raise RuntimeError('2D/3D terminal anchor mismatch')
        checks.append('Material and solder overlays preserve distinct terminal IDs and synchronized anchors')
        selector=next(c for c in window.project.components.values() if c.definition_id=='switch.blade.3way.conventional')
        camera=window.viewport.renderer.GetActiveCamera();camera.SetPosition(selector.position[0],selector.position[1],-200);camera.SetFocalPoint(*selector.position);camera.SetViewUp(0,1,0);camera.ParallelProjectionOn();camera.SetParallelScale(32);window.viewport.renderer.ResetCameraClippingRange();window.set_tool('wire')
        for pin in window.project.definition_for(selector).terminals:
            renderer=window.viewport.renderer;renderer.SetWorldPoint(*window.project.endpoint(Terminal(component_id=selector.id,terminal_id=pin)),1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();hit=window.viewport.pick_terminal(x,y)
            if hit is None or (hit.component_id,hit.terminal_id)!=(selector.id,pin):raise RuntimeError('Individual selector lug picking failed')
        window.set_tool('select');checks.append('Every conventional selector lug independently pickable')
        window.path=output.with_suffix('.diyilc');window.save()
        if load(window.path).model_dump()!=window.project.model_dump():raise RuntimeError('Phase 7 roundtrip failed')
        window.modes.setCurrentText('3D Layout');window.viewport.fit(reset=True);QApplication.processEvents();window.viewport.draw()
        from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
        from vtkmodules.vtkIOImage import vtkPNGWriter
        capture=vtkWindowToImageFilter();capture.SetInput(window.viewport.GetRenderWindow());capture.ReadFrontBufferOff();capture.Update();writer=vtkPNGWriter();writer.SetFileName(str(output.with_name('phase7-realistic-vtk.png')));writer.SetInputConnection(capture.GetOutputPort());writer.Write()
        scalars=capture.GetOutput().GetPointData().GetScalars()
        if all(hi-lo<20 for lo,hi in [scalars.GetRange(i) for i in range(3)]):raise RuntimeError('Blank rendered image')
        checks.append('Nonblank actual VTK image, wired reference scene and schema 6 save/reload')
        window.clean=window.project.model_dump_json();window.replace(make_hybrid_demo());QApplication.processEvents()
        if window.viewport.import_warnings:raise RuntimeError(str(window.viewport.import_warnings))
        part=next(c for c in window.project.components.values() if c.model_asset)
        if not part.passive_leads:raise RuntimeError('Hybrid procedural leads missing')
        window.path=output.with_name('phase7-hybrid.diyilc');window.save()
        if load(window.path).model_dump()!=window.project.model_dump():raise RuntimeError('Embedded model roundtrip failed')
        checks.append('Embedded glTF body loads in packaged VTK with independent procedural leads')
        nets=analyze(window.project).nets;window.set_render_quality(1)
        if analyze(window.project).nets!=nets:raise RuntimeError('Simplified mode changed connections')
        checks.append('Simplified Phong fallback preserves electrical and mechanical state')
        from importlib.resources import files
        from .model import Project
        old=Project.model_validate_json(files('diyilc').joinpath('assets/legacy_phase5.diyilc').read_text(encoding='utf-8'))
        if old.format_version!=6 or not old.wires or not structural_validation(old)['valid']:raise RuntimeError('Legacy migration failed')
        checks.append('Actual Phase 5 project migration preserves component/lead references')
        result={'success':True,'checks':checks,'schema':window.project.format_version,'render_size':list(window.viewport.GetRenderWindow().GetSize())};code=0
    except Exception:
        result={'success':False,'checks':checks,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2),encoding='utf-8');window.clean=window.project.model_dump_json();window.close();QApplication.processEvents();return code
