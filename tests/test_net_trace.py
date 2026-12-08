"""Independent path fixtures and Qt review regressions. No expected graph enters trace()."""
import base64,json,math,io
from pathlib import Path
import pytest
from PIL import Image,ImageDraw
from PySide6.QtWidgets import QApplication
from diyilc.visual_document import analyze
from diyilc.visual_review import VisualCandidate,VisualSession,reconstruct
from diyilc.net_trace import trace
from diyilc.net_review import net_groups,is_net,review_net,split_net,merge_nets
from diyilc.schematic_import import source_reference

@pytest.fixture(scope='module')
def app():return QApplication.instance() or QApplication([])

def drawing(kind='elbow',scale=1,stroke=2,angle=0):
 image=Image.new('RGB',(220*scale,180*scale),'white');paint=ImageDraw.Draw(image)
 routes={'elbow':[[(30,40),(110,40),(110,140),(190,140)]],'cross':[[(30,90),(190,90)],[(110,20),(110,160)]],'dot':[[(30,90),(190,90)],[(110,20),(110,160)]],'gap':[[(30,90),(100,90)],[(108,90),(190,90)]],'diagonal':[[(30,30),(190,150)]]}[kind]
 def point(p):return (round(p[0]*scale),round(p[1]*scale))
 for line in routes:paint.line([point(p) for p in line],fill='black',width=stroke*scale)
 if kind=='dot':x,y=point((110,90));r=stroke*scale*2;paint.ellipse((x-r,y-r,x+r,y+r),fill='black')
 ends=[(30,40),(190,140)] if kind=='elbow' else [(30,30),(190,150)] if kind=='diagonal' else [(30,90),(190,90),(110,20),(110,160)] if kind in ('cross','dot') else [(30,90),(190,90)]
 if angle:
  # PIL rotation, fixed canvas, and analytical inverse source mapping.
  image=image.rotate(angle,resample=Image.Resampling.NEAREST,fillcolor='white');cx=110;cy=90;a=math.radians(-angle)
  ends=[(cx+(x-cx)*math.cos(a)-(y-cy)*math.sin(a),cy+(x-cx)*math.sin(a)+(y-cy)*math.cos(a)) for x,y in ends]
 data=io.BytesIO();image.save(data,format='PNG');raw=data.getvalue()
 components=[VisualCandidate(id='C'+str(i),reference='C'+str(i),state='CONFIRMED',pins={'p':(x*scale,y*scale)},functions={'p':'signal'},evidence={'body_bounds':(-100,-100,1,1)}) for i,(x,y) in enumerate(ends)]
 return raw,components

def run_case(kind,scale=1,stroke=2,angle=0,reviews=()):
 raw,components=drawing(kind,scale,stroke,angle);d=analyze(raw,'.png',0,{});cs,stats=trace(d,components,[],'independent-case',False,False,reviews);return raw,cs,stats

def partitions(cs):
 from diyilc.schematic_import import Union
 u=Union();components=[c for c in cs if c.category=='component']
 for c in components:u.find((c.id,'p'))
 for c in cs:
  if c.category=='path' and len(c.endpoints)==2:
   for p in c.endpoints[1:]:u.join(c.endpoints[0],p)
 groups={}
 for c in components:groups.setdefault(u.find((c.id,'p')),set()).add(c.id)
 return {frozenset(g) for g in groups.values()}

@pytest.mark.parametrize('scale',[1,2,3])
@pytest.mark.parametrize('stroke',[1,2,4])
@pytest.mark.parametrize('kind',['elbow','diagonal'])
def test_scale_aware_paths_and_terminals(app,kind,scale,stroke):
 raw,cs,stats=run_case(kind,scale,stroke)
 assert partitions(cs)=={frozenset(['C0','C1'])}
 assert len(stats['terminal_attachments'])==2
 assert all(c.state!='CONFIRMED' for c in cs if c.category!='component')
 assert stats['pixel_to_source']==[1,1];assert stats['original_pixels_preserved']

@pytest.mark.parametrize('angle',[12,45,90])
def test_rotated_conductor_alignment(app,angle):
 raw,cs,stats=run_case('elbow',2,2,angle);assert partitions(cs)=={frozenset(['C0','C1'])}

@pytest.mark.parametrize('scale',[1,2,3])
@pytest.mark.parametrize('stroke',[1,2,4])
def test_filled_dots_are_proposals(app,scale,stroke):
 raw,cs,stats=run_case('dot',scale,stroke);assert partitions(cs)=={frozenset(['C0','C1','C2','C3'])}
 assert any(c.category=='junction' and c.evidence['classification']=='LIKELY CONNECTED' for c in cs)
 assert all(c.state!='CONFIRMED' for c in cs if c.category!='component')

@pytest.mark.parametrize('scale',[1,2,3])
def test_crossing_unresolved_until_explicit_review(app,scale):
 raw,cs,stats=run_case('cross',scale,2)
 paths=[c for c in cs if c.category=='path' and len(c.endpoints)==2];assert len(paths)==2
 assert all(c.unresolved for c in paths)
 s=VisualSession(candidates={c.id:c for c in cs})
 with pytest.raises(ValueError):s.confirm_many([c.id for c in paths])
 junction=next(c for c in cs if c.category=='junction');junction.decision='unconnected';s.confirm(junction.id)
 _,rerun,_=run_case('cross',scale,2,reviews=[s.candidates[junction.id]])
 assert partitions(rerun)=={frozenset(['C0','C1']),frozenset(['C2','C3'])}
 assert not any(c.unresolved for c in rerun if c.category=='path' and len(c.endpoints)==2)

@pytest.mark.parametrize('scale',[1,2,3])
def test_gaps_proposed_not_joined(app,scale):
 raw,cs,stats=run_case('gap',scale,2);assert partitions(cs)=={frozenset(['C0']),frozenset(['C1'])}
 assert any(c.evidence.get('bridge') for c in cs)
 for c in cs:
  if c.evidence.get('bridge'):assert c.state=='UNRESOLVED' and not c.endpoints


def simple_session():
 a=VisualCandidate(id='A',reference='R1',pins={'a':(0,0),'b':(10,0)},functions={'a':'signal','b':'signal'})
 b=VisualCandidate(id='B',reference='R2',pins={'a':(20,0),'b':(30,0)},functions={'a':'signal','b':'signal'})
 p=VisualCandidate(id='P',category='path',points=[(0,0),(20,0)],endpoints=[('A','a'),('B','a')],net_name='GND',domain='signal_ground',method='recognition: wire',evidence={'label_scope':'page:0','source_segments':[[(0,0),(20,0)]]})
 s=VisualSession(candidates={c.id:c for c in [a,b,p]});s.confirm_many(['A','B']);g=net_groups(list(s.candidates.values()),'fixture',0)[0];s.candidates[g.id]=g;return s,g

def test_whole_net_review_and_split_preserve_ids():
 s,g=simple_session();review_net(s,g.id,'CONFIRMED');assert s.candidates['P'].state=='CONFIRMED';assert s.candidates['A'].id=='A'
 split_net(s,g.id,['P']);assert s.candidates['P'].state=='REJECTED';assert s.candidates['A'].pins=={'a':(0,0),'b':(10,0)}

def test_reject_net_does_not_remove_components():
 s,g=simple_session();review_net(s,g.id,'REJECTED');assert s.candidates['P'].state=='REJECTED';assert s.candidates['A'].state=='CONFIRMED'

def test_net_confirmation_no_connect_atomic():
 s,g=simple_session();n=VisualCandidate(category='no_connect',endpoints=[('A','a')]);s.candidates[n.id]=n;s.confirm(n.id)
 with pytest.raises(ValueError):review_net(s,g.id,'CONFIRMED')
 assert s.candidates['P'].state=='PROPOSED';assert s.candidates[g.id].state=='PROPOSED'

def test_page_local_labels_do_not_connect_sheets():
 s,g=simple_session();s.confirm_many(['P']);b=s.candidates['B'].model_copy(deep=True);b.id='C';b.reference='R3';b.page=1;s.candidates[b.id]=b
 d=s.candidates['B'].model_copy(deep=True);d.id='D';d.reference='R4';d.page=1;s.candidates[d.id]=d
 p=s.candidates['P'].model_copy(deep=True);p.id='Q';p.page=1;p.endpoints=[('C','a'),('D','a')];p.evidence['label_scope']='page:1';s.candidates[p.id]=p;s.selected_pages=[0,1]
 source=source_reference(Path('scope.svg'),b'<svg/>','svg','manual_assisted');ir=reconstruct(source,s)
 assert len([n for n in ir.nets if n.name=='GND'])==2

def test_power_ground_semantics_block_bulk_tie():
 s,g=simple_session();s.candidates['P'].evidence['label_semantics']='signal_ground'
 p=s.candidates['P'].model_copy(deep=True);p.id='Q';p.net_name='PGND';p.endpoints=[('B','a'),('A','b')];p.evidence['label_semantics']='power_ground';s.candidates[p.id]=p
 with pytest.raises(ValueError,match='conflicting'):s.confirm_many(['P','Q'])
 assert s.candidates['P'].state=='PROPOSED'

def test_conflicting_singleton_ground_labels_cannot_hide_in_bulk_review():
 s,g=simple_session();s.candidates['P'].net_name='';review_net(s,g.id,'CONFIRMED')
 for key,endpoint,label,semantics in [('G1',['A','a'],'GND','signal_ground'),('G2',['B','a'],'PGND','power_ground')]:
  s.candidates[key]=VisualCandidate(id=key,category='text',net_name=label,domain='signal_ground',evidence={'record_type':'net_group','members':[],'terminals':[endpoint],'scope':'page:0','label_semantics':semantics})
 review_net(s,'G1','CONFIRMED')
 with pytest.raises(ValueError,match='conflicting'):review_net(s,'G2','CONFIRMED')
 assert s.candidates['G2'].state=='PROPOSED'

def test_singleton_named_net_cannot_override_no_connect():
 s,g=simple_session();nc=VisualCandidate(id='NC',category='no_connect',endpoints=[('A','a')]);s.candidates[nc.id]=nc;s.confirm(nc.id)
 for key,endpoint in [('G1',['A','a']),('G2',['B','a'])]:s.candidates[key]=VisualCandidate(id=key,category='text',net_name='GND',domain='signal_ground',evidence={'record_type':'net_group','members':[],'terminals':[endpoint],'scope':'page:0'})
 review_net(s,'G1','CONFIRMED')
 with pytest.raises(ValueError,match='no-connect'):review_net(s,'G2','CONFIRMED')
 assert s.candidates['G2'].state=='PROPOSED'

def test_worker_keeps_separate_anonymous_symbols_and_prefers_reviewed_identity():
 from diyilc.visual_worker import trace_components
 a=VisualCandidate(id='anon-a',kind='capacitor',bounds=(420,110,60,60),method='recognition: geometry')
 b=VisualCandidate(id='anon-b',kind='capacitor',bounds=(20,20,60,60),method='recognition: geometry')
 assert {c.id for c in trace_components([a,b],[])}=={'anon-a','anon-b'}
 reviewed=VisualCandidate(id='C1',reference='C1',kind='capacitor',bounds=(440,125,20,30),state='CONFIRMED')
 assert {c.id for c in trace_components([a,b],[reviewed])}=={'C1','anon-b'}

def test_merge_remains_proposal_and_rejects_domain_conflicts():
 s,g=simple_session()
 second=VisualCandidate(id='S',category='path',points=[(10,0),(30,0)],endpoints=[('A','b'),('B','b')],evidence={'source_segments':[[(10,0),(30,0)]]})
 s.candidates[second.id]=second
 h=next(c for c in net_groups([second],'fixture',0));s.candidates[h.id]=h
 with pytest.raises(ValueError,match='domains'):merge_nets(s,[g.id,h.id],[('A','a'),('A','b')])
 s.candidates[h.id].domain=g.domain
 key=merge_nets(s,[g.id,h.id],[('A','a'),('A','b')]);assert s.candidates[key].state=='PROPOSED'
 assert all(c.state!='CONFIRMED' for c in s.candidates.values() if c.category=='path')
 review_net(s,key,'CONFIRMED');assert all(s.candidates[m].state=='CONFIRMED' for m in s.candidates[key].evidence['members'])
 assert VisualSession.model_validate_json(s.model_dump_json()).model_dump(mode='json')==s.model_dump(mode='json')

def test_rerun_retains_confirmed_rejected_and_corrected_decisions():
 s,g=simple_session();review_net(s,g.id,'CONFIRMED');s.candidates['A'].corrections.append('Moved terminal')
 rejected=VisualCandidate(id='REJECT',category='path',state='REJECTED');s.candidates[rejected.id]=rejected
 before={k:c.model_dump() for k,c in s.candidates.items()}
 replacement=[c.model_copy(update={'state':'PROPOSED','points':[(999,999)]}) for c in s.candidates.values()]
 s.merge_recognition(replacement,0)
 assert all(s.candidates[k].model_dump()==v for k,v in before.items())

def test_symbol_and_text_lines_are_excluded_from_conductor_proposals(app):
 raw,seeds=drawing('elbow');document=analyze(raw,'.png',0,{})
 body=VisualCandidate(id='SYMBOL',reference='SW1',state='CONFIRMED',pins={},functions={},evidence={'body_bounds':(15,20,190,140)})
 candidates,stats=trace(document,[body],[],'body-mask',False,False)
 assert not any(c.category=='path' and c.endpoints for c in candidates)
 assert stats['observed_segments']==0
 candidates,stats=trace(document,seeds,[{'text':'annotation','position':(0,0),'bounds':(0,0,220,180)}],'text-mask',False,False)
 assert stats['observed_segments']==0

@pytest.mark.parametrize('scale',[1,2,3])
def test_hollow_circle_does_not_substitute_for_filled_junction_dot(app,scale):
 image=Image.new('RGB',(220*scale,180*scale),'white');paint=ImageDraw.Draw(image)
 for points in ([(30,90),(100,90)],[(120,90),(190,90)],[(110,20),(110,80)],[(110,100),(110,160)]):paint.line([(x*scale,y*scale) for x,y in points],fill='black',width=2*scale)
 paint.ellipse((100*scale,80*scale,120*scale,100*scale),outline='black',width=2*scale)
 data=io.BytesIO();image.save(data,format='PNG');_,seeds=drawing('cross',scale)
 cs,stats=trace(analyze(data.getvalue(),'.png',0,{}),seeds,[],'hollow-independent',False,False)
 assert not any(c.category=='junction' and c.evidence.get('classification')=='LIKELY CONNECTED' for c in cs)
 assert partitions(cs)!={frozenset(['C0','C1','C2','C3'])}

def test_independent_real_npn_wire_stage_is_not_given_expected_graph(app):
 import importlib.util
 spec=importlib.util.spec_from_file_location('benchmark_phase853',Path(__file__).parents[1]/'scripts/benchmark_phase853.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 result=module.assisted_npn()
 assert result['incorrect_proposed_terminal_pairs']==0
 assert result['automatic_confirmations']==0
 # Missed real-world attachments are measured, not silently filled from oracle.
 assert result['correct_proposed_terminal_pairs']>=3

def test_native_net_buttons_highlight_confirm_undo_redo_and_attachment_reject(app):
 from diyilc.visual_ui import VisualWorkspace
 from PySide6.QtCore import Qt
 from PySide6.QtTest import QTest
 from PySide6.QtWidgets import QPushButton
 raw=b'<svg xmlns="http://www.w3.org/2000/svg" width="60" height="40"></svg>'
 dialog=VisualWorkspace(source_reference(Path('buttons.svg'),raw,'svg','manual_assisted'),{})
 dialog.show();app.processEvents();dialog.cancel_analysis()
 try:
  session,group=simple_session();dialog.session=session;dialog.filter.setCurrentText('Terminal nets');dialog.refresh_tree();dialog.select_candidate(group.id)
  def click(key):QTest.mouseClick(dialog.findChild(QPushButton,key),Qt.MouseButton.LeftButton);app.processEvents()
  click('trace.highlight');assert dialog.net_highlight=={'P'}
  click('trace.confirm');assert dialog.session.candidates['P'].state=='CONFIRMED'
  click('visual.undo');assert dialog.session.candidates['P'].state=='PROPOSED'
  redo=next(b for b in dialog.findChildren(QPushButton) if b.text()=='Redo');QTest.mouseClick(redo,Qt.MouseButton.LeftButton);assert dialog.session.candidates['P'].state=='CONFIRMED'
  dialog.undo();attachment=VisualCandidate(id='ATTACH',category='text',points=[(0,0)],evidence={'record_type':'terminal_attachment','component':'A','pin':'a'})
  dialog.session.candidates[attachment.id]=attachment;dialog.filter.setCurrentText('All including rejected');dialog.refresh_tree();dialog.select_candidate(attachment.id);click('trace.attach.reject')
  assert dialog.session.candidates['P'].state=='UNRESOLVED';assert dialog.session.candidates['ATTACH'].state=='REJECTED'
  dialog.undo();assert dialog.session.candidates['P'].state=='PROPOSED'
 finally:dialog.reject();app.processEvents()

@pytest.mark.parametrize('name',['GND','AGND','PGND','CHASSIS','EARTH','VREF','VBIAS','+9V','-9V','+12V','-12V','B+','HT','VCC','VDD','VSS'])
def test_requested_label_names_preserved(name):
 from diyilc.net_trace import LABEL,SEMANTICS
 assert LABEL.fullmatch(name);assert name in SEMANTICS or name[0] in '+-'

@pytest.mark.parametrize('name',['pedal','amplifier','guitar'])
def test_real_qt_net_review_independent_oracles(app,tmp_path,name):
 from diyilc.desktop import Window,DARK
 from diyilc.net_exercise import exercise
 app.setStyleSheet(DARK);w=Window();w.show();app.processEvents()
 try:
  result=exercise(w,name,tmp_path/name);assert result['independent_oracle_match'];assert result['false_confirmed_connections']==0;assert result['manual_conductor_traces']==0
  if name=='pedal':assert result['manual_actions']<50
  assert result['save_reopen'];assert w.project.imported_schematic.ir.visual_review
 finally:w.clean=w.project.model_dump_json();w.close();app.processEvents()
