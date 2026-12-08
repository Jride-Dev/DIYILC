"""Phase 8 CAD-asset scene performance: same 25/50/100/250 instances across quality levels."""
import json,sys
from pathlib import Path
from time import perf_counter
from statistics import mean
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.model import Project,Terminal,Wire,PassiveLead,catalog
from diyilc.production_assets import registry,model_binding
from diyilc.model_assets import load_parts,imported_parts
from benchmark_phase7 import memory_mb
app=QApplication([]);w=Window();w.show();w.modes.setCurrentText('Split View');app.processEvents();results=[]
mode=1 if '--engineering' in sys.argv else 0
for count in (25,50,100,250):
    p=Project(name='Phase 8 CAD benchmark');defs=catalog();items=registry()['assets']
    for i in range(count):
        item=items[i%len(items)];d=defs['production.'+item['id']];part=p.add(d.definition_id,d,(i%10)*110,(i//10)*100)
        if i%6 in (1,2):
            previous=list(p.components.values())[-2]
            for index,pin in enumerate(d.terminals):part.passive_leads[pin]=PassiveLead(attachment=Terminal(component_id=previous.id,terminal_id=list(p.definition_for(previous).terminals)[index]),controls=[(part.position[0],part.position[1]+20,12)])
            part.position=(*part.position[:2],20)
        if i%6==5:
            previous=list(p.components.values())[-2];wire=Wire(source=Terminal(component_id=previous.id,terminal_id=next(iter(p.definition_for(previous).terminals))),destination=Terminal(component_id=part.id,terminal_id=next(iter(d.terminals))),controls=[(part.position[0],part.position[1]+20,5)],stripe_type='spiral');p.wires[wire.id]=wire
    imported_parts.cache_clear();start=perf_counter()
    for item in items:load_parts(model_binding(item['id']))
    model_ms=(perf_counter()-start)*1000;imported_parts.cache_clear()
    w.clean=w.project.model_dump_json();w.set_render_quality(mode);start=perf_counter();w.replace(p);app.processEvents();initial=(perf_counter()-start)*1000;w.fit();w.viewport.fit(reset=True)
    for _ in range(5):w.viewport.draw()
    camera=w.viewport.renderer.GetActiveCamera();part=next(iter(p.components.values()));wire=next(iter(p.wires.values()));keys=list(p.components)
    def orbit(i):camera.Azimuth(.5);w.viewport.draw()
    def zoom(i):camera.Dolly(1.005 if i%2==0 else 1/1.005);w.viewport.draw()
    def select(i):w.select(keys[i%len(keys)])
    def route(i):wire.controls[0]=(wire.controls[0][0]+.2,*wire.controls[0][1:]);w.refresh(inspector=False)
    row={'components':count,'wires':len(p.wires),'leads':sum(len(c.passive_leads) for c in p.components.values()),'initial_scene_ms':round(initial,3),'cold_model_load_ms':round(model_ms,3),'working_set_mib':memory_mb()}
    for name,operation,n in [('orbit',orbit,10),('zoom',zoom,10),('selection',select,3),('wire_update',route,3)]:
        samples=[]
        for i in range(n):start=perf_counter();operation(i);app.processEvents();samples.append((perf_counter()-start)*1000)
        row[name+'_average_ms']=round(mean(samples),3)
    results.append(row);print(json.dumps(row),flush=True)
Path(sys.argv[1]).write_text(json.dumps({'quality':'ENGINEERING' if mode else 'REALISTIC','configuration':{'window':[w.width(),w.height()],'vtk_pixels':list(w.viewport.GetRenderWindow().GetSize()),'method':'5 warmups; orbit/zoom 10 samples, selection/wire updates 3; cold load of the six shared models measured separately and cleared again before initial scene construction; whole-process working set includes accumulated caches','gpu':w.viewport.GetRenderWindow().ReportCapabilities().splitlines()[:3]},'measurements':results},indent=2)+'\n',encoding='utf-8');w.clean=w.project.model_dump_json();w.close()
