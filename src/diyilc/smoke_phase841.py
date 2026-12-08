"""Independent pickup conductor gestures in the actual staged/active executable."""
import json,traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication
from .desktop import Window
from .pickup_cable_exercise import exercise,exercise_3d,open_with_gui

def run(w,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);demos=[];modes=[];controlled=None
    try:
        from .pickup_cables import load_demo
        from .validation import pickup_topology
        for scheme,expected in (('series','series'),('split','coil_b_bypassed'),('parallel','parallel')):
            bundled=load_demo(scheme);cable=next(iter(bundled.cables.values()));assert pickup_topology(bundled,cable.pickup_component_id)['topology']==expected
        for scheme in ('series','split','parallel'):
            controlled=Window();controlled.show();QApplication.processEvents();path=output.with_name(output.stem+'-'+scheme+'.diyilc');demos.append(exercise(controlled,scheme,path));saved=controlled.project.model_dump()
            controlled.clean=controlled.project.model_dump_json();controlled.close();QApplication.processEvents()
            controlled=Window();controlled.show();QApplication.processEvents();assert open_with_gui(controlled,path).model_dump()==saved
            demos[-1]['closed_reopened_gui']=True;controlled.clean=controlled.project.model_dump_json();controlled.close();QApplication.processEvents()
        for quality in (0,1,2):modes.append(exercise_3d(w,quality))
        w.clean=w.project.model_dump_json()
        from .smoke_phase84 import run as previous
        earlier=output.with_name(output.stem+'-phase84.json');assert previous(w,earlier)==0
        result=json.loads(earlier.read_text());result.update(phase841=True,pickup_cable_gui_demos=demos,pickup_cable_3d_modes=modes)
        result['checks']=['Actual catalog placement, pickup context command, independent conductor mouse routing and partial completion','Series, split and parallel: separate shield, explicit shared junction, breakout/pickup/pot movement, Save, close and GUI Open','Engineering/Realistic/Inspection: actual 3D terminal clicks, disconnect/reconnect and breakout movement']+result['checks'];code=0
    except Exception:
        result=dict(success=False,phase841=True,demos=demos,modes=modes,error=traceback.format_exc());code=1
    finally:
        if controlled:controlled.clean=controlled.project.model_dump_json();controlled.close()
    output.write_text(json.dumps(result,indent=2)+'\n');return code
