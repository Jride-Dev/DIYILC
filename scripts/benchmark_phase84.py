"""Matched persisted scenes and native CPU/render profiles before/after optimization."""
import sys,json,cProfile,pstats,io,platform,subprocess
from pathlib import Path
from time import perf_counter
import numpy as np
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.model import Project,catalog,Terminal,Wire,save,load
from diyilc.model_assets import load_parts
from benchmark_phase7 import memory_mb
ROOT=Path(__file__).resolve().parents[1];fixtures=ROOT/'build/phase84-benchmark-scenes';fixtures.mkdir(exist_ok=True)
label=sys.argv[1] if len(sys.argv)>1 else 'before'
app=QApplication([]);w=Window();w.resize(1440,900);w.show();w.modes.setCurrentText('3D Layout');w.set_render_quality(0);app.processEvents()
def elapsed(fn):
    start=perf_counter();fn();return (perf_counter()-start)*1000
def summary(samples):return {k:round(float(f(samples)),3) for k,f in [('average',np.mean),('median',np.median),('p95',lambda a:np.percentile(a,95))]}
defs=catalog();keys=['production82.'+k for k in ('potentiometer.bourns_pdb241_gtr02','capacitor.cde225p_223_400','resistor.mrs25','switch.oak51993','pickup.sh4_jb','pickup.x2n_dp102','jack.switchcraft11_style')]+['production83.'+k for k in ('pickup.tv_classic_neck','pickup.dm_dp122','pickup.sd_sjb1_bridge','pickup.dm_dp415','switch.switchcraft12010x')]
rows=[]
for count in (25,50,100,250):
    path=fixtures/f'{count}.diyilc'
    if not path.exists():
        p=Project(name=f'Matched Phase 8.4 {count}')
        for i in range(count):p.add(keys[i%len(keys)],defs[keys[i%len(keys)]],(i%10)*120,(i//10)*100)
        parts=list(p.components.values())
        for i in range(0,count-1,4):
            a,b=parts[i:i+2];wire=Wire(source=Terminal(component_id=a.id,terminal_id=next(iter(p.definition_for(a).terminals))),destination=Terminal(component_id=b.id,terminal_id=next(iter(p.definition_for(b).terminals))),controls=[(a.position[0]+45,a.position[1]+35,5)],color='#627b95',stripe_type='spiral' if i%8==0 else 'none');p.wires[wire.id]=wire
        save(p,path)
    p=load(path);parts=list(p.components.values());w.clean=w.project.model_dump_json()
    first_asset=p.visual_model(parts[0]);first=elapsed(lambda:load_parts(first_asset));cached=elapsed(lambda:load_parts(first_asset))
    scene=elapsed(lambda:w.replace(p));app.processEvents();w.viewport.fit(reset=True)
    for _ in range(5):w.viewport.draw()
    camera=w.viewport.renderer.GetActiveCamera();orbit=[elapsed(lambda:(camera.Azimuth(2),w.viewport.draw())) for _ in range(24)]
    zoom=[elapsed(lambda:(camera.Zoom(1.01),w.viewport.draw())) for _ in range(8)]
    selections=[elapsed(lambda i=i:w.select(parts[i%2].id)) for i in range(8)]
    metadata=[]
    for i in range(4):
        parts[0].name=f'Benchmark metadata {i}';metadata.append(elapsed(lambda:w.refresh(geometry=False,inspector=False)))
    wire=next(iter(p.wires.values()));wire_updates=[];moves=[]
    for i in range(4):
        wire.controls=[(40,30+i,5)];wire_updates.append(elapsed(lambda:w.viewport.sync(p,w.selection)))
        parts[0].position=(i,0,0);moves.append(elapsed(lambda:w.refresh(inspector=False)))
    renderer=w.viewport.renderer;terminal=next(iter(w.viewport.terminal_actors.values()));point=p.endpoint(Terminal(component_id=terminal[0],terminal_id=terminal[1]));renderer.SetWorldPoint(*point,1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();w.viewport.wire_mode=True
    picks=[elapsed(lambda:w.viewport.pick_terminal(x,y)) for _ in range(8)];w.viewport.wire_mode=False
    profile=cProfile.Profile();profile.enable();w.select(parts[1].id);w.viewport.sync(p,w.selection);profile.disable();stream=io.StringIO();pstats.Stats(profile,stream=stream).sort_stats('cumtime').print_stats(35);(ROOT/f'build/phase84-{label}-{count}-profile.txt').write_text(stream.getvalue())
    actors=list(w.viewport.actors);mappers={a.GetMapper() for a in actors if a.GetMapper()};cells=sum(a.GetMapper().GetInput().GetNumberOfCells() for a in actors if a.GetMapper() and a.GetMapper().GetInput())
    rows.append(dict(components=count,wires=len(p.wires),actors=len(actors),terminal_actors=len(w.viewport.terminal_actors),unique_mappers=len(mappers),instance_cells=cells,material_variants=len({(a.GetProperty().GetColor(),a.GetProperty().GetMetallic(),a.GetProperty().GetRoughness()) for a in actors}),first_asset_load_ms=round(first,3),cached_asset_load_ms=round(cached,3),scene_ms=round(scene,3),orbit_ms=summary(orbit),zoom_ms=summary(zoom),selection_ms=summary(selections),terminal_pick_ms=summary(picks),wire_update_ms=summary(wire_updates),metadata_ms=summary(metadata),movement_ms=summary(moves),working_set_mib=memory_mb(),vtk_last_render_seconds=renderer.GetLastRenderTimeInSeconds()))
    print(count,rows[-1]['actors'],rows[-1]['orbit_ms'],rows[-1]['selection_ms'],flush=True)
hardware=subprocess.check_output(['powershell','-NoProfile','-Command',"$c=Get-CimInstance Win32_Processor;$g=Get-CimInstance Win32_VideoController;$s=Get-CimInstance Win32_ComputerSystem; @{cpu=$c.Name;gpu=$g.Name;ram_bytes=$s.TotalPhysicalMemory}|ConvertTo-Json -Compress"],text=True)
result=dict(label=label,platform=platform.platform(),hardware=json.loads(hardware),settings='Identical persisted build/phase84-benchmark-scenes fixtures; 1440x900, 3D Layout, REALISTIC, default studio lights; five warmups, 24 orbit, eight selection/zoom/pick samples, four metadata/wire/movement samples. Actor count is a draw-submission proxy, not a GPU-captured draw-call count. First asset import is process-cache cold on first fixture only; OS file cache uncontrolled.',scenes=rows)
(ROOT/f'docs/phase8_4_benchmark_{label}.json').write_text(json.dumps(result,indent=2)+'\n');w.clean=w.project.model_dump_json();w.close();app.processEvents()
