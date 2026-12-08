"""Identical scene and measurement configuration for Phase 7 before/after comparisons."""
import sys,json,platform,ctypes
from pathlib import Path
from time import perf_counter
from statistics import mean
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.model import Project,Terminal,Wire,catalog


def scene(count):
    p=Project(name='Phase 7 benchmark '+str(count));defs=catalog()
    keys=['pot.standard.single_gang','capacitor.generic.polyester_film','resistor.generic.metal_film','switch.blade.3way.conventional','pickup.seymour_duncan.sh4.bridge.4c.uncovered']
    for i in range(count):
        key=keys[i%5];part=p.add(key,defs[key],(i%10)*80,(i//10)*80)
        if i%5 in (1,2):
            pins=list(defs[key].terminals);target=list(p.components.values())[-2]
            from diyilc.model import PassiveLead
            for j,pin in enumerate(pins):part.passive_leads[pin]=PassiveLead(attachment=Terminal(component_id=target.id,terminal_id=list(p.definition_for(target).terminals)[j]),controls=[(part.position[0]+j*8,part.position[1]+20,10)])
        if i%5==4:
            previous=list(p.components.values())[-2]
            w=Wire(source=Terminal(component_id=previous.id,terminal_id=next(iter(p.definition_for(previous).terminals))),destination=Terminal(component_id=part.id,terminal_id=next(iter(defs[key].terminals))),stripe_type='spiral',controls=[(part.position[0],part.position[1]+30,5)])
            p.wires[w.id]=w
    return p


def memory_mb():
    class Counters(ctypes.Structure):
        _fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong),*[(n,ctypes.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]]
    if sys.platform=='win32':
        ctypes.windll.kernel32.GetCurrentProcess.restype=ctypes.c_void_p;ctypes.windll.psapi.GetProcessMemoryInfo.argtypes=[ctypes.c_void_p,ctypes.POINTER(Counters),ctypes.c_ulong]
        c=Counters();c.cb=ctypes.sizeof(c);ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(),ctypes.byref(c),c.cb);return round(c.WorkingSetSize/1048576,2)
    import resource
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2)

if __name__=='__main__':
    app=QApplication([]);w=Window();w.resize(1450,880);w.show();w.modes.setCurrentText('Split View');app.processEvents();results=[]
    if '--simplified' in sys.argv:w.set_render_quality(1)
    for count in (10,50,100,250):
        p=scene(count);w.clean=w.project.model_dump_json();start=perf_counter();w.replace(p);app.processEvents();construction=(perf_counter()-start)*1000;w.fit();w.viewport.fit(reset=True)
        for _ in range(5):w.viewport.draw()
        camera=w.viewport.renderer.GetActiveCamera();part=next(iter(p.components.values()));wire=next(iter(p.wires.values()))
        def orbit(i):camera.Azimuth(.5);w.viewport.draw()
        def zoom(i):camera.Dolly(1.005 if i%2==0 else 1/1.005);w.viewport.draw()
        def move(i):part.position=(part.position[0]+.2,*part.position[1:]);w.refresh(inspector=False)
        def route(i):wire.controls[0]=(wire.controls[0][0]+.2,*wire.controls[0][1:]);w.refresh(inspector=False)
        metrics={}
        for name,op,n in [('orbit',orbit,10),('zoom',zoom,10),('movement',move,3),('wire_update',route,3)]:
            samples=[]
            for i in range(n):
                start=perf_counter();op(i);app.processEvents();samples.append((perf_counter()-start)*1000)
            metrics[name+'_average_ms']=round(mean(samples),3)
        row={'components':count,'wires':len(p.wires),'leads':sum(len(x.passive_leads) for x in p.components.values()),'construction_ms':round(construction,3),'working_set_mb':memory_mb(),'actors':len(w.viewport.actors),**metrics};results.append(row);print(json.dumps(row),flush=True)
    output={'configuration':{'quality':getattr(w.viewport,'render_quality','baseline'),'platform':platform.platform(),'window':[w.width(),w.height()],'vtk_pixels':list(w.viewport.GetRenderWindow().GetSize()),'multisamples':w.viewport.GetRenderWindow().GetMultiSamples(),'gpu':w.viewport.GetRenderWindow().ReportCapabilities().splitlines()[:3],'method':'Same script/scene/camera/window before and after. Construction includes Qt refresh; 5 warmups, orbit/zoom 10 samples, movement/route 3 samples. Working set includes Python/Qt/VTK and prior scene/cache allocations, not isolated mesh memory.'},'measurements':results}
    Path(sys.argv[1]).write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8');w.clean=w.project.model_dump_json();w.close()
