"""Measured native renderer costs at 25/50/100 detailed components, fixed settings."""
import json,platform,subprocess
from pathlib import Path
from time import perf_counter
from statistics import mean
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.model import Project,catalog,Terminal,Wire
from diyilc.phase83 import registry
from diyilc.model_assets import load_parts
from benchmark_phase7 import memory_mb
def timed(fn):
    start=perf_counter();fn();return round((perf_counter()-start)*1000,3)
app=QApplication([]);w=Window();w.resize(1440,900);w.show();w.modes.setCurrentText('3D Layout');w.set_render_quality(0);app.processEvents()
defs=catalog();model=[]
for r in registry()['assets']:
    p=Project();part=p.add(r['definition_id'],defs[r['definition_id']],0,0);asset=p.visual_model(part)
    cold=timed(lambda:load_parts(asset));cached=timed(lambda:load_parts(asset));model.append(dict(id=r['id'],first_asset_load_ms=cold,cached_asset_load_ms=cached))
rows=[];keys=[r['definition_id'] for r in registry()['assets']]
for count in (25,50,100):
    p=Project(name=f'Phase 8.3 benchmark {count}')
    for i in range(count):p.add(keys[i%16],defs[keys[i%16]],(i%10)*130,(i//10)*100)
    parts=list(p.components.values());wire=Wire(source=Terminal(component_id=parts[0].id,terminal_id=next(iter(p.definition_for(parts[0]).terminals))),destination=Terminal(component_id=parts[1].id,terminal_id=next(iter(p.definition_for(parts[1]).terminals))),controls=[(50,50,4)]);p.wires[wire.id]=wire
    w.clean=w.project.model_dump_json();scene=timed(lambda:w.replace(p));app.processEvents();w.viewport.fit(reset=True)
    for _ in range(5):w.viewport.draw()
    camera=w.viewport.renderer.GetActiveCamera();orbit=[]
    for _ in range(12):orbit.append(timed(lambda:(camera.Azimuth(2),w.viewport.draw())))
    selected=timed(lambda:w.select(parts[0].id));wire.controls=[(50,55,4)];wiretime=timed(lambda:w.viewport.sync(p,parts[0].id))
    rows.append(dict(components=count,scene_construction_ms=scene,orbit_average_ms=round(mean(orbit),3),selection_response_ms=selected,wire_update_ms=wiretime,working_set_mib=memory_mb()))
hardware=subprocess.check_output(['powershell','-NoProfile','-Command',"$c=Get-CimInstance Win32_Processor;$g=Get-CimInstance Win32_VideoController;$s=Get-CimInstance Win32_ComputerSystem; @{cpu=$c.Name;gpu=$g.Name;ram_bytes=$s.TotalPhysicalMemory}|ConvertTo-Json -Compress"],text=True)
result=dict(platform=platform.platform(),python=platform.python_version(),hardware=json.loads(hardware),settings='1440x900 window, actual VTK Realistic, dark studio lighting, 3D Layout, five warmup renders / 12 orbit steps; model first-load then cached, scenes use warmed model resources; whole-process working set',comparison='Phase 8.2 used a 12-component Split View scene; timings are not a controlled improvement comparison',model_loads=model,scenes=rows)
Path('docs/phase8_3_benchmark.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result));w.clean=w.project.model_dump_json();w.close();app.processEvents()
