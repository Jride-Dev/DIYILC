"""Opt-in Phase 6 smoke checks for the actual packaged Qt/VTK application."""
import json
import traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication
from .model import Terminal,load
from .phase6 import make_phase6_demo
from .electrical import analyze


def run(window,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    checks=[]
    try:
        window.replace(make_phase6_demo())
        window.modes.setCurrentText('Split View');window.workspace.setSizes([500,500]);QApplication.processEvents()
        if not window.viewport.started:raise RuntimeError('VTK did not initialize')
        checks.append('Native startup, manufacturer demo and Split View')
        window.search.setText('DP100')
        if window.parts.topLevelItemCount()!=1:raise RuntimeError('Model filtering failed')
        window.search.setText('')
        first=next(p for p in window.project.components.values() if p.definition_id=='pickup.seymour_duncan.sh4.bridge.4c.uncovered')
        window.select(first.id)
        if not window.project.definition_for(first).engineering.pickup:raise RuntimeError('Missing pickup engineering')
        checks.append('Manufacturer/model filtering, preview and conductor inspector')
        window.show_terminal_labels(True);window.viewport.terminal_labels(True)
        for actor,(component_id,terminal_id) in window.viewport.terminal_actors.items():
            point=(*actor.GetPosition(),1);actual=actor.GetUserMatrix().MultiplyPoint(point)[:3]
            expected=window.project.endpoint(Terminal(component_id=component_id,terminal_id=terminal_id))
            if any(abs(a-b)>1e-8 for a,b in zip(actual,expected)):raise RuntimeError('2D/3D anchor mismatch')
        checks.append('All manufacturer and generic terminal anchors agree in 2D/3D')
        wire=next(iter(window.project.wires.values()))
        original=(wire.source.model_copy(),wire.destination.model_copy())
        window.set_wire_attribute(wire.id,'stripe_type','spiral');window.set_wire_attribute(wire.id,'diagram_style','custom')
        wire=window.project.wires[wire.id]
        if (wire.source,wire.destination)!=original:raise RuntimeError('Styling changed connectivity')
        window.project.set_waypoint(wire.id,0,(10,35,5))
        replacement=Terminal(component_id=first.id,terminal_id='coil_a_finish')
        window.reassign_wire_endpoint(wire.id,'source',replacement)
        if window.project.wires[wire.id].source!=replacement:raise RuntimeError('Reassignment failed')
        checks.append('Striped/custom diagram wire, bend update and endpoint reassignment')
        window.set_tool('wire');window.connect_terminal(replacement);window.set_tool('select')
        if window.pending or window.route_controls:raise RuntimeError('Wire cancellation failed')
        checks.append('Cancel incomplete wire without creating a connection')
        jack=next(p for p in window.project.components.values() if p.definition_id=='output_jack.neutrik.nmj6hcd2')
        before=[pair for pair in analyze(window.project).switch_contacts if pair[0][0]==jack.id]
        window.set_switch_position(jack.id,2)
        after=[pair for pair in analyze(window.project).switch_contacts if pair[0][0]==jack.id]
        if len(before)!=3 or after:raise RuntimeError('Jack insertion contacts incorrect')
        checks.append('Neutrik plug-removed/plug-inserted electrical states')
        window.modes.setCurrentText('3D Layout');QApplication.processEvents()
        camera=window.viewport.renderer.GetActiveCamera()
        camera.SetPosition(jack.position[0],jack.position[1],-200);camera.SetFocalPoint(*jack.position);camera.SetViewUp(0,1,0)
        camera.ParallelProjectionOn();camera.SetParallelScale(28)
        window.viewport.renderer.ResetCameraClippingRange();window.set_tool('wire')
        for terminal_id in window.project.definition_for(jack).terminals:
            point=window.project.endpoint(Terminal(component_id=jack.id,terminal_id=terminal_id))
            renderer=window.viewport.renderer;renderer.SetWorldPoint(*point,1);renderer.WorldToDisplay()
            x,y,_=renderer.GetDisplayPoint()
            terminal=window.viewport.pick_terminal(x,y)
            if terminal is None or (terminal.component_id,terminal.terminal_id)!=(jack.id,terminal_id):raise RuntimeError('PCB terminal picking failed')
        checks.append('All six documented Neutrik PCB contacts individually pickable')
        window.set_tool('select');window.path=output.with_suffix('.diyilc')
        if not window.save():raise RuntimeError('Save failed')
        snapshot=window.project.model_dump();window.replace(load(window.path),window.path)
        if window.project.model_dump()!=snapshot:raise RuntimeError('Reload changed engineering/wire data')
        checks.append('Schema 4 save/reopen preserves engineering, wires and scoped named nets')
        window.modes.setCurrentText('2D Layout');window.show_terminal_labels(True);QApplication.processEvents()
        window.export_png(output.with_suffix('.png'))
        window.modes.setCurrentText('Split View');window.fit();QApplication.processEvents();window.viewport.draw()
        checks.append('Original 2D artwork export and visible VTK rendering')
        from .validation import electrical_validation
        report=electrical_validation(window.project)
        if not report['structural']['valid']:raise RuntimeError('Phase 6 structural validation failed')
        if report['behavior_analysis']['whole_layout_correctness']!='NOT ESTABLISHED':raise RuntimeError('Unsupported certification')
        if not window.project.cables:raise RuntimeError('Cable snapshot missing')
        pickup=next(p for p in window.project.components.values() if p.definition_id=='pickup.seymour_duncan.prails.bridge.standard')
        data=window.project.definition_for(pickup).engineering
        if len(data.pickup.poles)!=7 or data.properties['conductor_mapping'].status!='PROVISIONAL':raise RuntimeError('Mixed pole engineering/evidence incorrect')
        window.set_wire_attribute(wire.id,'custom_conductor_mm',.65)
        window.set_wire_attribute(wire.id,'display_thickness_mm',2.5)
        window.set_wire_attribute(wire.id,'label_visible',True)
        window.set_wire_attribute(wire.id,'stripe_angle_degrees',35)
        if not window.save():raise RuntimeError('Phase 6 save failed')
        if load(window.path).model_dump()!=window.project.model_dump():raise RuntimeError('Phase 6 wire/cable roundtrip mismatch')
        window.viewport.fit(reset=True);QApplication.processEvents();window.viewport.draw()
        from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
        from vtkmodules.vtkIOImage import vtkPNGWriter
        capture=vtkWindowToImageFilter();capture.SetInput(window.viewport.GetRenderWindow());capture.ReadFrontBufferOff();capture.Update()
        writer=vtkPNGWriter();writer.SetFileName(str(output.with_name(output.stem+'-vtk.png')));writer.SetInputConnection(capture.GetOutputPort());writer.Write()
        pixels=capture.GetOutput().GetPointData().GetScalars()
        ranges=[pixels.GetRange(i) for i in range(3)]
        if all(high-low<20 for low,high in ranges):raise RuntimeError('VTK capture contains no visible scene')
        checks.append('Mixed blade/screw pickup, custom wire diameter/display width, cable snapshot and scoped diagnostics')
        checks.append('Nonblank packaged VTK image captured from actual render window')
        result={'success':True,'checks':checks,'components':len(window.project.components),'wires':len(window.project.wires),'schema':window.project.format_version,'vtk_pixels':list(window.viewport.GetRenderWindow().GetSize())}
        code=0
    except Exception:
        result={'success':False,'checks':checks,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    window.clean=window.project.model_dump_json();window.close();QApplication.processEvents()
    return code
