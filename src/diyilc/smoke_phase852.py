"""Frozen offline recognition, reviewed oracles, cross-view provenance and prior smoke."""
import json,time,traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication
from .recognition_exercise import exercise

def run(w,output):
    started=time.monotonic();output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);results=[]
    try:
        for name in ('pedal','amplifier','guitar'):
            r=exercise(w,name,output.with_name(output.stem+'-recognition-'+name));results.append(r)
            assert r['manual_actions']<r['baseline_actions']
            if name=='pedal':assert r['recognition_backend']['available'] and r['recognition_backend']['engine'].startswith('RapidOCR'),r['recognition_backend']
            link=w.project.imported_schematic;cid=next(iter(link.component_ids.values()));w.source_dock.show();w.select(cid);QApplication.processEvents();assert w.linked_source.markers
            source=w.linked_source;marker=next(m for m in source.markers if m[1]==cid and m[2] is None)
            from PySide6.QtCore import QPointF,Qt
            from PySide6.QtTest import QTest
            x,y,width,height=marker[0];QTest.mouseClick(source.viewport(),Qt.MouseButton.LeftButton,pos=source.mapFromScene(QPointF(x+width/2,y+height/2)));assert w.selection==cid
            w.source_dock.hide()
        from .visual_exercise import corpus
        from .visual_document import analyze
        from .recognition_ocr import windows_ocr
        d=analyze((corpus()/'pedal.png').read_bytes(),'.png',0,{})
        windows=windows_ocr(d);assert windows['available'],windows
        from .smoke_phase851 import run as previous
        earlier=output.with_name(output.stem+'-phase851.json');w.clean=w.project.model_dump_json();assert previous(w,earlier)==0
        result=json.loads(earlier.read_text());result.update(phase852=True,recognition_acceptance=results,windows_ocr_fallback={k:v for k,v in windows.items() if k!='words'},phase852_elapsed_seconds=round(time.monotonic()-started,3))
        result['checks'].insert(0,'Frozen optional local OCR models, real Qt assisted review, independent genre netlists, reduced actions, source/2D/3D/logical selection and Save/Open')
        code=0
    except Exception:result={'success':False,'phase852':True,'recognition_acceptance':results,'error':traceback.format_exc()};code=1
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return code
