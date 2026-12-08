"""Adversarial recognition tests; recognition never supplies an electrical oracle."""
import base64,json,sys,math
from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication
from diyilc.visual_document import analyze
from diyilc.recognition import recognize,reference,conductor_proposals
from diyilc.visual_review import VisualCandidate,VisualSession,reconstruct
from diyilc.schematic_import import source_reference
ROOT=Path(__file__).parents[1]/'src/diyilc/assets/visual_corpus'
@pytest.fixture(scope='module')
def app():return QApplication.instance() or QApplication([])
@pytest.mark.parametrize('value,kind,expected',[('100nF','capacitor',1e-7),('0.1uF','capacitor',1e-7),('47n','capacitor',47e-9),('22pF','capacitor',22e-12),('10µF','capacitor',1e-5),('10μF','capacitor',1e-5),('4k7','resistor',4700),('220R','resistor',220),('1M','resistor',1e6),('100K','resistor',1e5),('220Ω','resistor',220),('9V','battery',9),('12V','battery',12),('350V','battery',350)])
def test_values_use_existing_normalizer(value,kind,expected):
 from diyilc.schematic_values import extract_value
 assert extract_value(value,kind)[0]==pytest.approx(expected)
@pytest.mark.parametrize('ref',['R15','C10','D2','Q2','U2','IC2','SW2','J2','V2','T2','L2'])
def test_reference_families(ref):assert reference(ref)[0]==ref

def test_ocr_correction_is_explicit():
 assert reference('RI')==('R1','R',True)
 assert reference('COL') is None

def test_ocr_optional_disabled_does_not_load_models(app,monkeypatch):
 from diyilc.recognition_ocr import offline_ocr
 def forbidden(*a,**k):raise AssertionError('Optional engine import attempted')
 import importlib.util
 monkeypatch.setattr(importlib.util,'find_spec',forbidden)
 assert not offline_ocr({},False)['available']

def test_ocr_failure_falls_back_without_download(app,monkeypatch):
 from diyilc.recognition_ocr import offline_ocr
 import diyilc.recognition_ocr as module
 import importlib.util
 monkeypatch.setattr(importlib.util,'find_spec',lambda n:None)
 monkeypatch.setattr(module,'windows_ocr',lambda *a:dict(available=False,words=[],reason='No OS language'))
 assert offline_ocr({})['reason']=='No OS language'

@pytest.mark.parametrize('name',['pedal.svg','amplifier.pdf','guitar.svg'])
def test_native_proposals_match_independent_oracle_without_confirmation(app,name):
 p=ROOT/name;cs,stats=recognize(analyze(p.read_bytes(),p.suffix,0,{}),'source',False)
 oracle=json.loads((ROOT/(p.stem+'.oracle.json')).read_text());components={c.reference:c for c in cs if c.category=='component'}
 assert set(components)==set(oracle['components'])
 for ref,c in components.items():
  if not (name=='amplifier.pdf' and ref=='B1'):assert c.kind==oracle['components'][ref]['kind']
  assert c.value==oracle['components'][ref]['value'];assert set(c.pins)==set(oracle['components'][ref]['pins'])
 assert all(c.state=='PROPOSED' for c in cs);assert stats['automatic_confirmations']==0
 membership={pin:i for i,n in enumerate(oracle['nets']) for pin in n};byid={c.id:c.reference for c in components.values()}
 for c in cs:
  if c.category=='path':assert len({membership[byid[key]+':'+pin] for key,pin in c.endpoints})==1
 assert all(c.evidence for c in components.values())

@pytest.mark.parametrize('angle,mirror',[(0,False),(90,False),(180,True),(270,True)])
def test_template_rotation_mirror_roundtrip(angle,mirror):
 from diyilc.symbol_templates import render_template,match_symbol
 result=match_symbol(render_template('resistor',angle,mirror),['resistor','capacitor','battery'])
 assert result[0]['kind']=='resistor';assert result[0]['score']>.98

def component(ref,position,pin='1'):
 return VisualCandidate(id=ref,reference=ref,pins={pin:position},functions={pin:'signal'},bounds=(position[0]-1,position[1]-1,2,2),evidence={'body_bounds':(position[0]-1,position[1]-1,2,2)})

def test_atomic_bulk_does_not_override_no_connect():
 a=component('R1',(0,0));b=component('R2',(10,0));n=VisualCandidate(category='no_connect',endpoints=[(a.id,'1')]);path=VisualCandidate(category='path',endpoints=[(a.id,'1'),(b.id,'1')])
 session=VisualSession(candidates={c.id:c for c in (a,b,n,path)});session.confirm(a.id);session.confirm(n.id)
 with pytest.raises(ValueError,match='no-connect'):session.confirm_many([b.id,path.id])
 assert session.candidates[b.id].state=='PROPOSED';assert session.candidates[path.id].state=='PROPOSED'

def test_ambiguity_prevents_bulk_confirmation():
 c=component('R1',(0,0));c.method='recognition: test';c.unresolved=['Competing value ownership']
 s=VisualSession(candidates={c.id:c})
 with pytest.raises(ValueError,match='Competing'):s.confirm_many([c.id])
 assert s.candidates[c.id].state=='PROPOSED'

def test_reanalysis_preserves_corrected_ids_and_region():
 a=component('R1',(0,0));a.state='CONFIRMED';a.value='reviewed';b=component('R2',(50,0));c=component('R3',(20,0));b.method=c.method='recognition: test';s=VisualSession(candidates={v.id:v for v in (a,b,c)})
 replacement=a.model_copy(deep=True);replacement.value='machine';fresh=component('R4',(20,0));s.merge_recognition([replacement,fresh],0,(-5,-5,35,10))
 assert s.candidates[a.id].value=='reviewed';assert b.id in s.candidates;assert c.id not in s.candidates;assert fresh.id in s.candidates

def test_crossings_and_gaps_never_create_a_conductor():
 a=component('R1',(-10,0));b=component('R2',(10,0));c=component('R3',(0,-10));d=component('R4',(0,10));shapes=[{'index':0,'points':[(-10,0),(10,0)]},{'index':1,'points':[(0,-10),(0,10)]}]
 # Body regions are deliberately outside the conductor to isolate endpoint behavior.
 for v in (a,b,c,d):v.evidence['body_bounds']=(100,100,1,1)
 result=conductor_proposals({'page':0,'shapes':[]},shapes,[a,b,c,d],set(),'source')
 assert sum(v.category=='path' for v in result)==2
 crossing=next(v for v in result if v.category=='crossing');assert crossing.decision=='unknown';assert crossing.unresolved
 gap=[{'index':0,'points':[(-10,0),(-1,0)]},{'index':1,'points':[(1,0),(10,0)]}]
 assert not conductor_proposals({'page':0,'shapes':[]},gap,[a,b],set(),'source')

def test_ground_domains_remain_separate(app):
 a,b,c,d=[component('R'+str(i),(i*10,0)) for i in range(1,5)]
 x=VisualCandidate(category='path',endpoints=[(a.id,'1'),(b.id,'1')],net_name='GND',domain='signal_ground');y=VisualCandidate(category='path',endpoints=[(c.id,'1'),(d.id,'1')],net_name='GND',domain='chassis_ground')
 s=VisualSession(candidates={v.id:v for v in (a,b,c,d,x,y)});s.confirm_many(list(s.candidates));source=source_reference(Path('source.svg'),b'<svg/>','svg','manual_assisted')
 ir=reconstruct(source,s);assert len(ir.nets)==2;assert {n.domain for n in ir.nets}=={'signal_ground','chassis_ground'}

def test_installed_rapidocr_offline_python314(app,monkeypatch):
 import socket
 from diyilc.recognition_ocr import offline_ocr
 monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:(_ for _ in ()).throw(AssertionError('Network forbidden')))
 d=analyze((ROOT/'pedal.png').read_bytes(),'.png',0,{})
 r=offline_ocr(d);assert r['available'];assert r['engine'].startswith('RapidOCR');assert not r['model_downloaded'];assert any(w['text']=='R1' for w in r['words'])

def test_save_reload_evidence(app,tmp_path):
 from diyilc.model import Project,save,load
 from diyilc.schematic_layout import generate_project
 p=ROOT/'pedal.svg';cs,stats=recognize(analyze(p.read_bytes(),'.svg',0,{}),'stable',False);s=VisualSession(candidates={c.id:c for c in cs})
 for c in cs:
  if c.category=='component':c.unresolved=[]
 s.confirm_many([c.id for c in cs]);project=generate_project(reconstruct(source_reference(p,p.read_bytes(),'svg','manual_assisted'),s),acknowledged=True)
 path=tmp_path/'recognition.diyilc';save(project,path);restored=load(path)
 assert restored.imported_schematic.ir.visual_review.model_dump(mode='json')==s.model_dump(mode='json')
 assert restored.imported_schematic.ir.source.content_base64

@pytest.mark.parametrize('name',['pedal','amplifier','guitar'])
def test_assisted_real_qt_review_and_action_reduction(app,tmp_path,name):
 from diyilc.desktop import Window,DARK
 from diyilc.recognition_exercise import exercise
 app.setStyleSheet(DARK);w=Window();w.show();app.processEvents()
 try:
  result=exercise(w,name,tmp_path/name);assert result['manual_actions']<result['baseline_actions'];assert result['independent_oracle_match'];assert result['save_reopen']
  link=w.project.imported_schematic;ref=next(iter(link.component_ids));cid=link.component_ids[ref];w.source_dock.show();w.select(cid);app.processEvents();assert w.linked_source.project is w.project
  assert w.linked_source.markers;w.modes.setCurrentText('Schematic');app.processEvents();assert w.schematic.nodes[ref].isSelected()
 finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()

def test_bulk_conflicting_ground_domains_are_atomic():
 a,b,c=[component('R'+str(i),(i*10,0)) for i in range(1,4)]
 x=VisualCandidate(category='path',endpoints=[(a.id,'1'),(b.id,'1')],net_name='GND',domain='signal_ground');y=VisualCandidate(category='path',endpoints=[(b.id,'1'),(c.id,'1')],net_name='CHASSIS',domain='chassis_ground')
 s=VisualSession(candidates={v.id:v for v in (a,b,c,x,y)})
 with pytest.raises(ValueError,match='conflicting'):s.confirm_many(list(s.candidates))
 assert all(v.state=='PROPOSED' for v in s.candidates.values())

@pytest.mark.parametrize('dot,filled,expected',[(False,False,'UNRESOLVED'),(True,False,'UNRESOLVED'),(True,True,'LIKELY CONNECTED')])
def test_local_junction_evidence_requires_filled_dot(app,dot,filled,expected):
 from diyilc.recognition import junction_evidence
 svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path d="M10 50 L90 50 M50 10 L50 90" stroke="black" fill="none" stroke-width="1"/>'
 if dot:svg+='<circle cx="50" cy="50" r="4" fill="'+('black' if filled else 'white')+'" stroke="black"/>'
 svg+='</svg>';d=analyze(svg.encode(),'.svg',0,{})
 assert junction_evidence(d,(50,50))['classification']==expected

def test_crop_ocr_coordinates_return_to_original_source(app,monkeypatch):
 import diyilc.recognition_ocr as ocr
 d=analyze((ROOT/'pedal.png').read_bytes(),'.png',0,{})
 seen=[]
 def fake(document,enabled):
  seen.append((document['width'],document['height']))
  return {'words':[{'text':'R1','position':(10,10),'bounds':(10,0,15,10),'method':'test OCR'}],'available':True}
 monkeypatch.setattr(ocr,'offline_ocr',fake)
 cs,stats=recognize(d,'stable',True,(50,100,200,200))
 assert seen==[(200,200)];assert stats['text_words'][0]['position']==(60,110);assert stats['text_words'][0]['bounds']==(60,100,15,10)
 assert stats['ocr']['source_region']==(50,100,200,200)

def test_qt_crop_rerun_preserves_reviewed_correction_and_other_regions(app):
 import time
 from PySide6.QtCore import Qt,QProcess
 from PySide6.QtTest import QTest
 from PySide6.QtWidgets import QPushButton
 from diyilc.visual_ui import VisualWorkspace
 from diyilc.visual_exercise import wait_loaded
 from diyilc.model import catalog
 p=ROOT/'pedal.svg';dialog=VisualWorkspace(source_reference(p,p.read_bytes(),'svg','manual_assisted'),catalog());dialog.show();app.processEvents()
 def run_button(key):
  QTest.mouseClick(dialog.findChild(QPushButton,key),Qt.MouseButton.LeftButton);start=time.monotonic()
  while dialog.process.state()!=QProcess.ProcessState.NotRunning and time.monotonic()-start<30:QTest.qWait(20)
  app.processEvents();assert dialog.process.state()==QProcess.ProcessState.NotRunning,dialog.status.text()
 try:
  wait_loaded(dialog);run_button('visual.recognize');battery=next(c for c in dialog.session.candidates.values() if c.reference=='B1');other=next(c for c in dialog.session.candidates.values() if c.reference=='R1');dialog.select_candidate(battery.id)
  dialog.value.selectAll();QTest.keyClicks(dialog.value,'9.1V');QTest.mouseClick(dialog.findChild(QPushButton,'visual.apply'),Qt.MouseButton.LeftButton);QTest.mouseClick(dialog.findChild(QPushButton,'visual.confirm'),Qt.MouseButton.LeftButton)
  dialog.display_options()['crop']=(30,30,210,210);run_button('visual.recognize_region')
  assert dialog.session.candidates[battery.id].value=='9.1V';assert dialog.session.candidates[battery.id].state=='CONFIRMED';assert other.id in dialog.session.candidates
 finally:dialog.reject();app.processEvents()

def test_split_segment_crossing_cannot_create_a_joined_net_proposal():
 points=[(-10,0),(10,0),(0,-10),(0,10)]
 components=[component('R'+str(i),p) for i,p in enumerate(points)]
 for c in components:c.evidence['body_bounds']=(100,100,1,1)
 shapes=[{'index':i,'points':[p,(0,0)]} for i,p in enumerate(points)]
 result=conductor_proposals({'page':0,'shapes':[]},shapes,components,set(),'source')
 assert not any(c.category=='path' for c in result)
 junction=next(c for c in result if c.category=='junction');assert junction.state=='UNRESOLVED';assert junction.decision=='unknown'
 s=VisualSession(candidates={c.id:c for c in result})
 with pytest.raises(ValueError):s.confirm_many(list(s.candidates))

def test_split_segment_dot_branch_is_proposed_and_requires_review(app):
 svg=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="4" fill="black"/></svg>'
 d=analyze(svg,'.svg',0,{})
 points=[(10,50),(90,50),(50,10),(50,90)];components=[component('R'+str(i),p) for i,p in enumerate(points)]
 for c in components:c.evidence['body_bounds']=(200,200,1,1)
 shapes=[{'index':i,'points':[p,(50,50)]} for i,p in enumerate(points)]
 result=conductor_proposals(d,shapes,components,set(),'source')
 assert sum(c.category=='path' for c in result)==3
 junction=next(c for c in result if c.category=='junction');assert junction.decision=='connected';assert junction.state=='PROPOSED'
 assert junction.evidence['classification']=='LIKELY CONNECTED'
 assert all(c.state!='CONFIRMED' for c in result)
