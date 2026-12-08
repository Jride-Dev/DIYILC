"""Frozen-application geometry/terminal/marking checks for the complete twelve-model batch."""
import json,hashlib,traceback
from pathlib import Path
from importlib.resources import files
from PySide6.QtWidgets import QApplication
from .phase82 import registry,make_demo
from .model import Project,catalog,Terminal,load
from .electrical import analyze

def run(w,output):
 output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);assets=[];checks=[]
 try:
  for item in registry()['assets']:
   data=files('diyilc').joinpath('assets/production/'+item['file']);assert hashlib.sha256(data.read_bytes()).hexdigest()==item['sha256'];assert files('diyilc').joinpath('assets/production/'+item['thumbnail']).is_file()
   p=Project();d=catalog()['production82.'+item['id']];part=p.add(d.definition_id,d,0,0);w.clean=w.project.model_dump_json();w.replace(p);w.modes.setCurrentText('Split View');QApplication.processEvents();nets=analyze(p).nets
   for mode in (0,1,2):
    w.set_render_quality(mode);QApplication.processEvents();assert not w.viewport.import_warnings and analyze(p).nets==nets
    assert len(w.viewport.terminal_actors)==len(d.terminals)
    renderer=w.viewport.renderer;camera=renderer.GetActiveCamera();camera.SetPosition(0,0,-200);camera.SetFocalPoint(0,0,0);camera.SetViewUp(0,1,0);camera.ParallelProjectionOn();camera.SetParallelScale(45);renderer.ResetCameraClippingRange();w.viewport.wire_mode=True
    for actor,(owner,pin) in w.viewport.terminal_actors.items():
     actual=actor.GetUserMatrix().MultiplyPoint((*actor.GetPosition(),1))[:3];expected=p.endpoint(Terminal(component_id=owner,terminal_id=pin));assert all(abs(a-b)<1e-6 for a,b in zip(actual,expected))
     renderer.SetWorldPoint(*expected,1);renderer.WorldToDisplay();x,y,_=renderer.GetDisplayPoint();assert w.viewport.pick_terminal(x,y)==Terminal(component_id=owner,terminal_id=pin)
   w.viewport.wire_mode=False;w.select(part.id);part.place(20,10,90);w.refresh();w.path=output.with_name(output.stem+'-'+item['id']+'.diyilc');assert w.save() and load(w.path)==w.project
   assets.append({'id':item['id'],'glb_and_thumbnail':True,'all_quality_modes':True,'all_terminals_picked_and_aligned':True,'rotation_selection_roundtrip':True})
  assert len(assets)==12
  checks.append('All twelve detailed GLBs and thumbnails load; every terminal aligns and picks in REALISTIC, ENGINEERING and INSPECTION')
  w.clean=w.project.model_dump_json();w.replace(make_demo());w.set_render_quality(0);w.modes.setCurrentText('Split View');w.fit();w.viewport.fit(reset=True);QApplication.processEvents();p=w.project;nets=analyze(p).nets
  installed=[part for part in p.components.values() if part.passive_leads];assert len(installed)==3
  for part in installed:
   dims=p.definition_for(part).dimensions;p.position_body_along_span(part.id,.25);assert p.definition_for(part).dimensions==dims
  assert analyze(p).nets==nets;w.refresh();w.path=output.with_name(output.stem+'-twelve-installations.diyilc');assert w.save() and load(w.path)==p
  from .capture import capture_window
  capture_window(w,output.with_name(output.stem+'-twelve-installations.png'))
  checks.append('Capacitor over a pot, capacitor between pots, resistor from switch to ground: independent fixed bodies, leads and portable snapshots')
  from .smoke_phase81 import run as regression
  legacy_output=output.with_name(output.stem+'-phase81.json');assert regression(w,legacy_output)==0
  previous=json.loads(legacy_output.read_text(encoding='utf-8'));result={**previous,'phase82':True,'phase82_assets':assets,'phase82_assets_tested':12,'checks':checks+previous['checks']};code=0
 except Exception:
  result={'success':False,'phase82_assets':assets,'checks':checks,'error':traceback.format_exc()};code=1
  w.clean=w.project.model_dump_json();w.close()
 output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return code
