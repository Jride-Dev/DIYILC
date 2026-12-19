"""Structured circuit import acceptance plus the previous permanent-release smoke chain."""
import json,traceback
from pathlib import Path
from importlib.resources import files
from .schematic_exercise import exercise
from .schematic_import import read_source
from .schematic_layout import generate_project,compare_source

def run(w,output):
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    try:
        circuits=[]
        for path in sorted(Path(str(files('diyilc')/'assets/schematics')).glob('*.xml')):
            ir=read_source(path);project=generate_project(ir,acknowledged=True)
            expected=json.loads(path.with_suffix('.expected.json').read_text())
            assert {frozenset(p.reference+':'+p.pin for p in n.pins) for n in ir.nets}=={frozenset(n) for n in expected['nets']}
            assert compare_source(project)['connectivity_match'];circuits.append(path.stem)
        assert set(circuits)=={'A_passive','B_audio','C_primary_booster','D_dual_opamp','E_fuzz',
                               'F_tube_hv','G_guitar','H_multicore','audio-pad','rc-output','board_audio'}
        primary=exercise(w,output.with_name(output.stem+'-primary.json'))
        from .smoke_phase841 import run as previous
        earlier=output.with_name(output.stem+'-phase841.json');w.clean=w.project.model_dump_json();assert previous(w,earlier)==0
        result=json.loads(earlier.read_text());result.update(phase85=True,structured_circuits=circuits,structured_gui_acceptance=primary)
        result['checks'].insert(0,'KiCad XML eleven net oracles, real import review, explicit resistor pin mapping, linked schematic/2D/3D, Save and GUI Open')
        code=0
    except Exception:result={'success':False,'phase85':True,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return code
