"""Opt-in packaged GUI smoke test; writes evidence and exits without dialogs."""
import json
import traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication
from .model import Terminal, load
from .phase4 import POT_ID, make_phase4_demo


def run(window, output):
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    checks=[]
    try:
        window.replace(make_phase4_demo())
        window.modes.setCurrentText('Split View')
        window.workspace.setSizes([500,500])
        QApplication.processEvents()
        if not window.viewport.started or not window.canvas.scene().items():
            raise RuntimeError('2D/3D initialization failed')
        checks.append('GUI startup and Split View')
        for index,key in enumerate(k for k in window.definitions if k.startswith('switch.blade.')):
            window.drop_part(key,index*160,180)
        checks.append('Catalog and all five switch placements')
        pot=next(p for p in window.project.components.values() if p.definition_id==POT_ID)
        original=pot.properties.copy()
        window.select(pot.id)
        window.change_pot_size(pot.id,16)
        if window.project.definition_for(pot).dimensions[0]!=16 or pot.properties!=original:
            raise RuntimeError('Pot size independence failed')
        checks.append('Pot size selection and electrical independence')
        switch=next(p for p in window.project.components.values() if p.definition_id=='switch.blade.5way.oak_grigsby_super')
        camera=window.viewport.renderer.GetActiveCamera()
        camera.SetPosition(switch.position[0],switch.position[1],250)
        camera.SetFocalPoint(*switch.position);camera.SetViewUp(0,1,0)
        camera.ParallelProjectionOn();camera.SetParallelScale(40)
        window.viewport.renderer.ResetCameraClippingRange()
        window.set_tool('wire')
        QApplication.processEvents()
        renderer=window.viewport.renderer
        for terminal_id in window.project.definition_for(switch).terminals:
            endpoint=Terminal(component_id=switch.id,terminal_id=terminal_id)
            renderer.SetWorldPoint(*window.project.endpoint(endpoint),1);renderer.WorldToDisplay()
            x,y,_=renderer.GetDisplayPoint()
            if not window.viewport.picker.Pick(x,y,0,renderer):
                raise RuntimeError(f'Cannot pick {terminal_id}')
            if window.viewport.terminal_actors.get(window.viewport.picker.GetActor())!=(switch.id,terminal_id):
                raise RuntimeError(f'Wrong picked terminal {terminal_id}')
        checks.append('All 24 Super Switch lugs picked in VTK')
        for terminal_id in ('pole_a_common','pole_b_common'):
            endpoint=Terminal(component_id=switch.id,terminal_id=terminal_id)
            renderer.SetWorldPoint(*window.project.endpoint(endpoint),1);renderer.WorldToDisplay()
            x,y,_=renderer.GetDisplayPoint();x,y=round(x),round(y)
            window.viewport.interactor.SetEventPosition(x,y);window.viewport.press_point=(x,y)
            window.viewport.release(window.viewport.style,None)
        wire=window.project.wires.get(window.selection)
        if wire is None or wire.source.terminal_id!='pole_a_common' or wire.destination.terminal_id!='pole_b_common':
            raise RuntimeError('3D terminal wire connection failed')
        checks.append('Wire connection through 3D release handler')
        path=output.with_suffix('.diyilc')
        window.path=path
        if not window.save():raise RuntimeError('Save failed')
        saved=window.project.model_dump()
        window.replace(load(path),path)
        if window.project.model_dump()!=saved:raise RuntimeError('Reload changed project')
        checks.append('Project save and reopen')
        window.modes.setCurrentText('2D Layout');QApplication.processEvents()
        window.export_png(output.with_suffix('.png'))
        window.modes.setCurrentText('3D Layout');QApplication.processEvents()
        window.viewport.fit(reset=True);window.viewport.draw()
        checks.append('2D export and visible 3D render')
        result={'success':True,'checks':checks,'project':str(path),'render_pixels':list(window.viewport.GetRenderWindow().GetSize())}
        status=0
    except Exception:
        result={'success':False,'checks':checks,'error':traceback.format_exc()}
        status=1
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    window.clean=window.project.model_dump_json()
    window.close()
    QApplication.processEvents()
    return status
