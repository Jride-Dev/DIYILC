"""Repeatable visible Qt/VTK benchmark for the isolated housing bevel prototype."""
import json
import platform
from pathlib import Path
from statistics import median
from time import perf_counter
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.model import Project
from diyilc.phase4 import make_phase4_demo


def benchmark(output):
    app=QApplication.instance() or QApplication([])
    window=Window()
    window.show()
    window.replace(make_phase4_demo())
    window.modes.setCurrentText('Split View')
    app.processEvents()
    window.workspace.setSizes([500,500])
    app.processEvents()
    window.fit()
    serialized=window.project.model_dump_json()
    results={}
    try:
        for enabled in (False,True):
            window.project=Project.model_validate_json(serialized)
            window.viewport.beveled_housing=enabled
            window.refresh()
            camera=window.viewport.renderer.GetActiveCamera()
            for _ in range(10): window.viewport.draw()
            parts=list(window.project.components.values())
            switch=next(p for p in parts if p.definition_id=='switch.blade.3way.conventional')
            def orbit(i):
                camera.Azimuth(.5); window.viewport.draw()
            def zoom(i):
                camera.Dolly(1.005 if i%2==0 else 1/1.005)
                window.viewport.renderer.ResetCameraClippingRange();window.viewport.draw()
            def selection(i):window.select(parts[i%len(parts)].id)
            def movement(i):
                switch.place(switch.position[0]+(.2 if i%2==0 else -.2),switch.position[1],switch.orientation[2])
                window.refresh(inspector=False)
            def rotation(i):
                switch.place(*switch.position[:2],switch.orientation[2]+(1 if i%2==0 else -1))
                window.refresh(inspector=False)
            wire=next(iter(window.project.wires.values()))
            def wire_update(i):
                wire.controls=[(20,40,8+i%2)]
                window.refresh(inspector=False)
            def split_sync(i):window.refresh(inspector=False)
            metrics={}
            for name,action in [('orbit',orbit),('zoom',zoom),('selection',selection),('movement',movement),('rotation',rotation),('wire_update',wire_update),('split_sync',split_sync)]:
                samples=[]
                for i in range(40):
                    start=perf_counter();action(i);app.processEvents()
                    samples.append((perf_counter()-start)*1000)
                samples.sort()
                metrics[name]={'median_ms':round(median(samples),3),'p95_ms':round(samples[int(len(samples)*.95)-1],3)}
            geometry=sum(a.GetMapper().GetInput().GetNumberOfCells() for a in window.viewport.actors)
            results['beveled' if enabled else 'plain']={'metrics':metrics,'scene_cells':geometry,'actors':len(window.viewport.actors)}
        results['environment']={'platform':platform.platform(),'cpu':platform.processor(),
            'components':len(window.project.components),'wires':len(window.project.wires),
            'window_pixels':[window.width(),window.height()],
            'render_window_pixels':list(window.viewport.GetRenderWindow().GetSize()),
            'multisamples':window.viewport.GetRenderWindow().GetMultiSamples(),
            'method':'Same Phase 4 comparison project, plain housing versus bevel on one 3-way housing; 10 warmup renders, 40 timed synchronous samples per operation. Render and Qt event processing included; excludes human input latency. Other meshes cached in both variants.',
            'gpu':'\n'.join(window.viewport.GetRenderWindow().ReportCapabilities().splitlines()[:3])}
        Path(output).write_text(json.dumps(results,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in results.items() if k!='environment'},indent=2))
    finally:
        window.clean=window.project.model_dump_json();window.close();app.processEvents()


if __name__=='__main__':
    import sys
    benchmark(sys.argv[1] if len(sys.argv)>1 else 'build/phase4-benchmark.json')
