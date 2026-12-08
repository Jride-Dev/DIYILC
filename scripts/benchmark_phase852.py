"""Independent corpus metrics. Expected answers are loaded only by this evaluator."""
import base64,hashlib,json,time,sys
from collections import Counter
from pathlib import Path
from PySide6.QtWidgets import QApplication
from diyilc.visual_document import analyze
from diyilc.recognition import recognize
from diyilc.recognition_ocr import windows_ocr,offline_ocr
ROOT=Path(__file__).resolve().parents[1];CORPUS=ROOT/'src/diyilc/assets/visual_corpus'
def run(output):
 app=QApplication.instance() or QApplication([]);records=[]
 ownership_oracle=json.loads((ROOT/'docs/research/phase8_5_2_text_ownership_oracle.json').read_text())
 for entry in json.loads((CORPUS/'manifest.json').read_text())['sources']:
  p=CORPUS/entry['source'];oracle_path=CORPUS/(entry.get('electrical_oracle') or 'not-an-oracle')
  if not oracle_path.is_file():continue
  oracle=json.loads(oracle_path.read_text());started=time.monotonic();doc=analyze(p.read_bytes(),p.suffix,0,{})
  cs,status=recognize(doc,hashlib.sha256(p.read_bytes()).hexdigest());components=[c for c in cs if c.category=='component'];byref={c.reference:c for c in components};expected=oracle['components']
  classified=sum(c.kind!='unknown' for c in components)
  true=sum(c.reference in expected and c.kind==expected[c.reference]['kind'] for c in components)
  values=sum(r in byref and byref[r].value==e['value'] for r,e in expected.items())
  tokens=[*expected,*[e['value'] for e in expected.values()]];recognized=[t['text'] for t in status['text_words']]
  membership={pin:i for i,n in enumerate(oracle['nets']) for pin in n};false=0;correct=0;proposed=[]
  for c in cs:
   if c.category!='path':continue
   pair=[next((v.reference for v in components if v.id==key),'?')+':'+pin for key,pin in c.endpoints];proposed.append(pair)
   if len(pair)==2 and all(p in membership for p in pair) and membership[pair[0]]==membership[pair[1]]:correct+=1
   else:false+=1
  guide=CORPUS/(p.stem.split('_')[0]+'.manual.json');term_hits=0;term_total=sum(len(e['pins']) for e in expected.values())
  if guide.exists():
   import math
   for item in json.loads(guide.read_text())['components']:
    c=byref.get(item['reference'])
    if c:
     term_hits+=sum(pin in c.pins and math.dist(c.pins[pin],pos)<=5 for pin,pos in item['pins'].items())
  ownership=None
  genre=p.stem.split('_')[0]
  if 'rotated' not in p.stem and genre in ownership_oracle:
   import math
   positions=ownership_oracle[genre];assigned=[c for c in components if c.evidence.get('value_assignments')]
   hits=sum(c.reference in positions and math.dist(c.evidence['value_assignments'][0]['position'],positions[c.reference])<=12 for c in assigned)
   ownership={'correct_locations':hits,'assigned_values':len(assigned),'expected_values':len(positions),'tolerance_source_units':12,'scope':'Declared unrotated text-position oracle; independent of recognized spelling'}
  records.append({'text_component_assignment':ownership,'source':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'classification_precision':{'correct':true,'proposals':len(components),'classified':classified,'unknown':len(components)-classified,'precision':true/classified if classified else None},'classification_recall':{'correct':true,'expected':len(expected)},'exact_reference_value_text_recall':{'matched':sum((Counter(tokens)&Counter(recognized)).values()),'expected_tokens':len(tokens)},'value_extraction':{'correct':values,'expected':len(expected)},'text_ownership_given_recognized_value':{'correct':sum(r in byref and byref[r].value==e['value'] for r,e in expected.items() if e['value'] in recognized),'eligible':sum(e['value'] in recognized for e in expected.values())},'terminal_detection_5_source_units':{'correct':term_hits,'expected':term_total},'proposed_terminal_pair_connections':{'correct':correct,'incorrect_or_unmatched':false,'pairs':proposed},'false_confirmed_electrical_connections':0,'automatic_confirmations':0,'ocr':status['ocr'],'elapsed_seconds':round(time.monotonic()-started,3),'junction_precision':None,'junction_recall':None,'full_net_reconstruction_accuracy':None})
 extra=ROOT/'src/diyilc/assets/recognition_corpus';p=extra/'fender_tonestack_cc0.png';doc=analyze(p.read_bytes(),'.png',0,{})
 cs,st=recognize(doc,hashlib.sha256(p.read_bytes()).hexdigest());real={'source':p.name,'expected_components':8,'proposals':[{'kind':c.kind,'bounds':c.bounds,'reference':c.reference} for c in cs if c.category=='component'],'ocr_texts':[t['text'] for t in st['text_words']],'full_acceptance':False}
 engines=[]
 for name in ('pedal.png','amplifier.png','guitar.png'):
  p=CORPUS/name;d=analyze(p.read_bytes(),'.png',0,{});oracle=json.loads((CORPUS/(p.stem+'.oracle.json')).read_text());tokens=[*oracle['components'],*[c['value'] for c in oracle['components'].values()]]
  for engine,scale in [('windows',1),('windows',2),('rapidocr',None)]:
   r=windows_ocr(d,True,scale) if engine=='windows' else offline_ocr(d)
   words=[w['text'] for w in r['words']];engines.append({'source':name,'engine':engine,'scale':scale,'matched_exact_tokens':sum((Counter(tokens)&Counter(words)).values()),'expected_tokens':len(tokens),**{k:v for k,v in r.items() if k!='words'}})
 result={'version':1,'scope':'Small authored corpus plus one CC0 real-world schematic; no broad recognition accuracy claim','recognition':records,'real_world':real,'ocr_engine_evaluation':engines,'junction_metrics_note':'Not measured as a population; separate adversarial regression tests exercise dot/no-dot/gap/domain cases'}
 Path(output).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return result
if __name__=='__main__':run(sys.argv[1])
