"""Repeatable interaction timings for the Phase 5 manufacturer/style demonstration."""
import json,platform
from pathlib import Path
from statistics import median
from time import perf_counter
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.phase5 import make_phase5_demo

app=QApplication.instance() or QApplication([])
window=Window();window.show();window.replace(make_phase5_demo())
window.modes.setCurrentText('Split View');window.workspace.setSizes([500,500]);app.processEvents();window.fit()
try:
    camera=window.viewport.renderer.GetActiveCamera()
    for _ in range(10):window.viewport.draw()
    part=next(iter(window.project.components.values()));wire=next(iter(window.project.wires.values()));parts=list(window.project.components)
    def orbit(i):camera.Azimuth(.5);window.viewport.draw()
    def zoom(i):
        camera.Dolly(1.005 if i%2==0 else 1/1.005);window.viewport.renderer.ResetCameraClippingRange();window.viewport.draw()
    def select(i):window.select(parts[i%len(parts)])
    def move(i):
        part.place(part.position[0]+.2,part.position[1],part.orientation[2]);window.refresh(inspector=False)
    def rotate(i):
        part.place(*part.position[:2],part.orientation[2]+1);window.refresh(inspector=False)
    def reroute(i):
        wire.controls[0]=(wire.controls[0][0]+.2,wire.controls[0][1],wire.controls[0][2]);window.refresh(inspector=False)
    def sync(i):window.refresh(inspector=False)
    metrics={}
    for name,operation in [('orbit',orbit),('zoom',zoom),('selection',select),('movement_new_poses',move),('rotation_new_poses',rotate),('wire_reroute_new_paths',reroute),('split_sync',sync)]:
        samples=[]
        for i in range(30):
            start=perf_counter();operation(i);app.processEvents();samples.append((perf_counter()-start)*1000)
        samples.sort();metrics[name]={'median_ms':round(median(samples),3),'p95_ms':round(samples[28],3)}
    result={'metrics':metrics,'components':len(window.project.components),'wires':len(window.project.wires),
        'actors':len(window.viewport.actors),'scene_cells':sum(a.GetMapper().GetInput().GetNumberOfCells() for a in window.viewport.actors),
        'platform':platform.platform(),'cpu':platform.processor(),'gpu':'\n'.join(window.viewport.GetRenderWindow().ReportCapabilities().splitlines()[:3]),
        'window_pixels':[window.width(),window.height()],'vtk_pixels':list(window.viewport.GetRenderWindow().GetSize()),
        'multisamples':window.viewport.GetRenderWindow().GetMultiSamples(),
        'method':'10 warmup renders; 30 synchronous render/Qt event samples per operation. Movement/rotation/rerouting use new poses/paths each sample. No comparison against a different Phase 4 scene is implied.'}
    Path('docs/phase5_benchmark.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(metrics))
finally:
    window.clean=window.project.model_dump_json();window.close();app.processEvents()
