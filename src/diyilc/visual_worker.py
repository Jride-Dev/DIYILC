"""Disposable offline decoder with OS memory limit and parent-enforced timeout/cancellation."""
import base64,json,sys,time
from pathlib import Path
_job=None

def trace_components(candidates,seeds):
    """Retain independent anonymous proposals; reviewed identity wins duplicates."""
    # Unidentified machine bodies remain review evidence, not extra source devices
    # in an already reviewed circuit's terminal partitions. Assign an identity or
    # explicitly review them before including their terminal hypotheses in tracing.
    def eligible(c):return c.category=='component' and c.state!='REJECTED' and not (
        c.method.startswith('recognition:') and not c.reference and not c.corrections and
        c.state!='CONFIRMED' and c.evidence.get('recognition_evidence'))
    selected={c.id:c for c in candidates if eligible(c)}
    for seed in seeds:
        if not eligible(seed):continue
        same=[c for c in selected.values() if seed.reference and c.reference==seed.reference]
        if seed.state=='CONFIRMED' or seed.corrections or not same and seed.method.startswith(('manual','recognition:')):
            for old in same:selected.pop(old.id,None)
            selected[seed.id]=seed
    reviewed=[c for c in selected.values() if c.state=='CONFIRMED' or c.corrections]
    for proposal in list(selected.values()):
        if proposal.reference or proposal.state=='CONFIRMED' or proposal.corrections:continue
        box=proposal.evidence.get('body_bounds',proposal.bounds);px,py=box[0]+box[2]/2,box[1]+box[3]/2;matches=[]
        for c in reviewed:
            if c.kind!=proposal.kind or c.id==proposal.id:continue
            x,y,w,h=c.evidence.get('body_bounds',c.bounds)
            if abs(px-(x+w/2))<=w*.25 and abs(py-(y+h/2))<=h*.25:matches.append(c)
        if len(matches)==1:selected.pop(proposal.id,None)
    return list(selected.values())

def peak_memory_bytes():
    if sys.platform!='win32':return None
    import ctypes as c
    from ctypes import wintypes as w
    class Counters(c.Structure):
        _fields_=[('cb',w.DWORD),('faults',w.DWORD)]+[(name,c.c_size_t) for name in ('peak_working','working','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile')]
    counters=Counters();counters.cb=c.sizeof(counters)
    kernel=c.WinDLL('kernel32');kernel.GetCurrentProcess.restype=w.HANDLE
    psapi=c.WinDLL('psapi');psapi.GetProcessMemoryInfo.argtypes=[w.HANDLE,c.c_void_p,w.DWORD]
    if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),c.byref(counters),c.sizeof(counters)):return counters.peak_working
    return None

def memory_limit():
    global _job
    if sys.platform!='win32':
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(1536*1024**2,1536*1024**2));return True
    import ctypes as c
    from ctypes import wintypes as w
    class Basic(c.Structure):_fields_=[('per_process',c.c_int64),('per_job',c.c_int64),('flags',w.DWORD),('min_work',c.c_size_t),('max_work',c.c_size_t),('active',w.DWORD),('affinity',c.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
    class IO(c.Structure):_fields_=[(n,c.c_uint64) for n in ('r_ops','w_ops','o_ops','r_bytes','w_bytes','o_bytes')]
    class Info(c.Structure):_fields_=[('basic',Basic),('io',IO),('process_memory',c.c_size_t),('job_memory',c.c_size_t),('peak_process',c.c_size_t),('peak_job',c.c_size_t)]
    kernel=c.WinDLL('kernel32',use_last_error=True);kernel.CreateJobObjectW.restype=w.HANDLE;kernel.GetCurrentProcess.restype=w.HANDLE
    kernel.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD];kernel.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    _job=kernel.CreateJobObjectW(None,None);info=Info();info.basic.flags=0x2300;info.process_memory=768*1024**2;info.job_memory=768*1024**2
    return bool(kernel.SetInformationJobObject(_job,9,c.byref(info),c.sizeof(info)) and kernel.AssignProcessToJobObject(_job,kernel.GetCurrentProcess()))

def main(request,output):
    started=time.monotonic()
    try:
        limited=memory_limit()
        if not limited:raise ValueError('Could not establish worker memory limit')
        if Path(request).stat().st_size>28_000_000:raise ValueError('Oversized worker request')
        data=json.loads(Path(request).read_text(encoding='utf-8'));raw=base64.b64decode(data['source'],validate=True)
        from PySide6.QtGui import QGuiApplication
        # Windows' offscreen plugin lacks the normal system font database. A GUI
        # application with the windows plugin creates no visible widget here.
        app=QGuiApplication.instance() or QGuiApplication(['visual-worker','-platform','windows' if sys.platform=='win32' else 'offscreen'])
        from PySide6.QtGui import QFontMetrics,QFont
        if not all(QFontMetrics(QFont()).inFontUcs4(ord(ch)) for ch in 'GUITAR R1 4k7'):raise ValueError('Preview font database is unavailable')
        from .visual_document import analyze,propose
        result=analyze(raw,data['suffix'],data.get('page',0),data.get('options',{}))
        if data.get('recognition'):
            import hashlib
            from .recognition import recognize
            candidates,result['recognition']=recognize(result,hashlib.sha256(raw).hexdigest(),data.get('ocr',True),data.get('region'))
            if data.get('auto_trace'):
                from .visual_review import VisualCandidate
                from .net_trace import trace
                seeds=[VisualCandidate.model_validate(c) for c in data.get('components',[])][:300]
                candidates,result['auto_trace']=trace(result,trace_components(candidates,seeds),result['recognition']['text_words'],hashlib.sha256(raw).hexdigest(),data.get('ocr',True),data.get('refine_terminals',True),[VisualCandidate.model_validate(c) for c in data.get('junction_reviews',[])][:100])
        else:candidates=propose(result)
        result['candidates']=[c.model_dump(mode='json') for c in candidates];result['memory_limit_mb']=768;result['preview_latin_font_coverage']=True
        result['worker_elapsed_seconds']=round(time.monotonic()-started,3);result['worker_peak_working_set_bytes']=peak_memory_bytes()
        payload={'success':True,'document':result}
    except Exception as exc:payload={'success':False,'error':type(exc).__name__+': '+str(exc)}
    Path(output).write_text(json.dumps(payload,allow_nan=False),encoding='utf-8');return 0 if payload['success'] else 1

if __name__=='__main__':raise SystemExit(main(sys.argv[1],sys.argv[2]))
