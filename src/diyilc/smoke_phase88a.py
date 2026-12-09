"""Frozen baseline acceptance plus real component recognition/review/layout checks."""
import json,traceback
from pathlib import Path
from importlib.resources import files

def run(window,output):
    from .smoke_beta import run as baseline
    from .recognition88a_exercise import exercise
    output=Path(output);base=output.with_name(output.stem+'-baseline.json')
    code=baseline(window,base)
    result=json.loads(base.read_text())
    if code==0:
        try:
            source=Path(str(files('diyilc')/'assets/recognition_corpus/lm386-fragment.svg'))
            result['recognition88a']=exercise(window,source,output.with_name(output.stem+'-recognition'))
        except Exception:result.update(success=False,error=traceback.format_exc());code=1
    output.write_text(json.dumps(result,indent=2)+'\n')
    return code
