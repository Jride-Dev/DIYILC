"""Twelve-model inspection/workspace performance on this host, not a 250-part claim."""
import json
from pathlib import Path
from time import perf_counter
from statistics import mean
from PySide6.QtWidgets import QApplication
from diyilc.desktop import Window
from diyilc.phase82 import make_demo
from benchmark_phase7 import memory_mb
app=QApplication([]);w=Window();w.show();w.modes.setCurrentText('Split View');app.processEvents();rows=[]
for index,name in ((0,'REALISTIC'),(1,'ENGINEERING'),(2,'INSPECTION')):
 w.clean=w.project.model_dump_json();w.set_render_quality(index);start=perf_counter();w.replace(make_demo());app.processEvents();load_ms=(perf_counter()-start)*1000;w.viewport.fit(reset=True)
 for _ in range(5):w.viewport.draw()
 camera=w.viewport.renderer.GetActiveCamera();times=[]
 for _ in range(10):
  start=perf_counter();camera.Azimuth(1);w.viewport.draw();times.append((perf_counter()-start)*1000)
 rows.append({'mode':name,'components':12,'installed_passive_leads':6,'scene_ms':round(load_ms,3),'orbit_average_ms':round(mean(times),3),'working_set_mib':memory_mb()})
Path('docs/phase82_benchmark.json').write_text(json.dumps({'method':'Same 12-model Split View scene; mode order REALISTIC/ENGINEERING/INSPECTION; first mode includes cold asset loading, later modes reuse caches; five warmups, ten orbit samples; whole-process working set; not a controlled comparison with previous phases','measurements':rows},indent=2)+'\n',encoding='utf-8');print(json.dumps(rows));w.clean=w.project.model_dump_json();w.close();app.processEvents()
