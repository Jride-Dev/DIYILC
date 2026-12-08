"""Frozen worker decoding, three manual reconstruction oracles and previous smoke chain."""
import json,traceback,time
from pathlib import Path
from PySide6.QtWidgets import QApplication
from .visual_exercise import exercise,corpus,wait_loaded
from .visual_ui import VisualWorkspace
from .schematic_import import source_reference

def run(w,output):
    started=time.monotonic();output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);results=[]
    try:
        for name in ('pedal','amplifier','guitar'):results.append(exercise(w,name,output.with_name(output.stem+'-'+name)))
        formats=[]
        for name in ('pedal_low.jpg','pedal_scan.pdf','mixed.pdf','rotated.pdf'):
            path=corpus()/name;source=source_reference(path,path.read_bytes(),path.suffix[1:],'manual_assisted');dialog=VisualWorkspace(source,w.definitions,w);dialog.show();QApplication.processEvents()
            try:wait_loaded(dialog);formats.append({'source':name,'classification':dialog.frames[0]['classification'],'memory_limit_mb':dialog.frames[0]['memory_limit_mb']})
            finally:dialog.reject();QApplication.processEvents()
        from .smoke_phase85 import run as previous
        earlier=output.with_name(output.stem+'-phase85.json');w.clean=w.project.model_dump_json();assert previous(w,earlier)==0
        result=json.loads(earlier.read_text());result.update(phase851=True,visual_manual_acceptance=results,visual_worker_formats=formats,elapsed_seconds=round(time.monotonic()-started,3))
        result['checks'].insert(0,'Actual visual File import, isolated memory-limited decoder, explicit source region/pin/value assignment, traced conductors and crossing decisions, reviewed packages, independent pedal/amplifier/guitar oracles, 2D/3D and portable Save/Open')
        code=0
    except Exception:result={'success':False,'phase851':True,'visual_manual_acceptance':results,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return code
