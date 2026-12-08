"""Frozen net review acceptance and inherited regression smoke, with owned staging."""
import json,time,traceback,tempfile
from pathlib import Path
from .net_exercise import exercise

def run(w,output):
    started=time.monotonic();output=Path(output);results=[]
    try:
        for name in ('pedal','amplifier','guitar'):
            results.append(exercise(w,name,output.with_name(output.stem+'-net-'+name)))
        assert results[0]['manual_actions']<50
        from .net_tube_exercise import exercise as tube_exercise
        tube=tube_exercise(w,Path('F:/DIYILC/tests/fixtures/net_tube'),output.with_name(output.stem+'-tube-stage'))
        from .smoke_phase852 import run as previous
        # Legacy smoke writes large embedded-source projects. Keep this run's
        # scratch data in a private build directory, preserving existing evidence.
        build=Path('F:/DIYILC/build');build.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='phase853-inherited-',dir=build) as folder:
            earlier=Path(folder)/'inherited.json';w.clean=w.project.model_dump_json()
            assert previous(w,earlier)==0
            inherited=json.loads(earlier.read_text())
            owned_bytes=sum(p.stat().st_size for p in Path(folder).rglob('*') if p.is_file())
        result={'success':True,'phase853':True,'net_review_acceptance':results,'tube_stage_acceptance':tube,'inherited_smoke':inherited,'inherited_temporary_bytes_cleaned':owned_bytes,'elapsed_seconds':round(time.monotonic()-started,3),'checks':['Actual Qt auto-trace worker, per-cell correction, net bulk confirmation, independent electrical oracles, Save/Open, editable 2D/3D/logical views','Plate/cathode resistor tube stage: automatic drawn paths from reviewed functional source terminals, preserved high-voltage warning','All inherited frozen OCR, import, assets and electrical smoke checks']};code=0
    except Exception:result={'success':False,'phase853':True,'net_review_acceptance':results,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return code
