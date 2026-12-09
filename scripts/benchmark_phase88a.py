"""Independent component-level measurements; annotations never enter recognition."""
import argparse
import base64
import hashlib
import json
import math
import subprocess
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FIXTURES=ROOT/'tests/fixtures/recognition88a'

def overlap(a,b):
    x,y,w,h=a;u,v,s,t=b
    inter=max(0,min(x+w,u+s)-max(x,u))*max(0,min(y+h,v+t)-max(y,v))
    return inter/max(1,w*h+s*t-inter)

def score(candidates,oracle):
    from diyilc.recognition_components import compatible
    from diyilc.schematic_values import extract_value
    truth=oracle['components'];pred=[c for c in candidates if c.category=='component']
    edges=sorted([(overlap(c.evidence.get('body_bounds',c.bounds),t['bounds']),i,ref)
                  for i,c in enumerate(pred) for ref,t in truth.items()],reverse=True)
    matches={};used=set()
    for iou,i,ref in edges:
        if iou>=.15 and i not in matches and ref not in used:matches[i]=ref;used.add(ref)
    family=sum(compatible(pred[i].kind,truth[ref]['kind']) for i,ref in matches.items())
    ref_correct=sum(pred[i].reference==ref for i,ref in matches.items())
    value_correct=0;value_total=0;terminal_hits=0;terminal_total=0
    for i,ref in matches.items():
        c=pred[i];expected=truth[ref]
        if expected.get('value'):
            value_total+=1
            a,unit=extract_value(c.value,expected['kind']);b,_=extract_value(expected['value'],expected['kind'])
            value_correct+=int(a is not None and b is not None and math.isclose(a,b,rel_tol=1e-6) or c.value.casefold()==expected['value'].casefold())
        expected_points=expected.get('terminals',[]);terminal_total+=len(expected_points)
        used_pins=set()
        for p in expected_points:
            options=sorted((math.dist(p,q),pin) for pin,q in c.pins.items() if pin not in used_pins)
            if options and options[0][0]<=10:terminal_hits+=1;used_pins.add(options[0][1])
    refs=[c.reference for c in pred if c.reference]
    return {'annotated_targets':len(truth),'component_proposals':len(pred),'localized_targets':len(matches),
            'detection_recall':len(matches)/len(truth) if truth else None,
            'precision_scope':oracle.get('precision_scope','complete authored component set'),
            'detection_precision':len(matches)/len(pred) if pred and 'precision_scope' not in oracle else None,
            'correct_family_on_localized_targets':family,'correct_references_on_localized_targets':ref_correct,
            'correct_values_on_localized_targets':value_correct,'scored_values':value_total,
            'terminal_hits_within_10_source_units':terminal_hits,'scored_terminal_positions':terminal_total,
            'duplicate_reference_proposals':len(refs)-len(set(refs)),
            'unmatched_targets':sorted(set(truth)-used),
            'unmatched_proposals':[{'reference':c.reference,'kind':c.kind,'bounds':c.evidence.get('body_bounds',c.bounds)} for i,c in enumerate(pred) if i not in matches],
            'false_confirmed_connections':sum(c.category=='path' and c.state=='CONFIRMED' for c in candidates),
            'automatic_confirmations':sum(c.state=='CONFIRMED' for c in candidates)}

def worker(path,folder):
    folder.mkdir(parents=True,exist_ok=True);request=folder/'request.json';output=folder/'result.json'
    request.write_text(json.dumps({'source':base64.b64encode(path.read_bytes()).decode(),'suffix':path.suffix,'page':0,'recognition':True,'ocr':True}))
    started=time.perf_counter()
    try:
        p=subprocess.run([sys.executable,'-m','diyilc.visual_worker',str(request),str(output)],cwd=ROOT,capture_output=True,timeout=35)
        payload=json.loads(output.read_text())
        if not payload['success']:return {'error':payload['error'],'seconds':time.perf_counter()-started},None
        d=payload['document'];return {'seconds':time.perf_counter()-started,'worker_seconds':d['worker_elapsed_seconds'],
            'worker_peak_bytes':d['worker_peak_working_set_bytes'],'memory_limit_mb':d['memory_limit_mb']},d
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:return {'error':type(exc).__name__+': '+str(exc),'seconds':time.perf_counter()-started},None

def masks(document,folder):
    import cv2,numpy as np
    from diyilc.recognition_geometry import detect_geometry
    from diyilc.recognition import reference,PART
    from diyilc.recognition_components import value_family
    image=cv2.imdecode(np.frombuffer(base64.b64decode(document['original_png']),np.uint8),cv2.IMREAD_COLOR)
    sx,sy=document['width']/image.shape[1],document['height']/image.shape[0]
    legacy=image.copy();separated=image.copy();texts=document['recognition']['text_words']
    for t in texts:
        x,y=t['position'];x,y,w,h=t.get('bounds',(x,y-12,len(t['text'])*6,14))
        left=max(0,int(x/sx));right=min(image.shape[1],math.ceil((x+w)/sx));top=max(0,int(y/sy));bottom=min(image.shape[0],math.ceil((y+h)/sy))
        legacy[top:bottom,left:right]=255
        # Diagnostic separation only. Production geometry uses original pixels/layers,
        # not these OCR rectangles; doubtful tokens never erase a resistor zigzag.
        if reference(t['text']) or value_family(t['text'],PART):separated[top:bottom,left:right]=255
    counts={};results={}
    for name,pixels in [('original',image),('legacy-text-masked',legacy),('semantic-text-separated',separated)]:
        cv2.imwrite(str(folder/(name+'.png')),pixels)
        data=dict(document,original_png=base64.b64encode(cv2.imencode('.png',pixels)[1]).decode())
        bs,stats=detect_geometry(data);results[name]={'body_candidates':len(bs),'terminal_candidates':sum(len(b['terminals']) for b in bs)}
        counts[name]=int(np.count_nonzero(cv2.cvtColor(pixels,cv2.COLOR_BGR2GRAY)<205))
    return {'ink_pixels':counts,'detector_comparison':results,'original_source_unchanged':True,
            'wire_preservation':'Ink counts are not wire accuracy. Obscured connections are never bridged; no independent geometry-only wire oracle exists for the private source.'}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--local-source',type=Path);parser.add_argument('--evaluate-holdout',action='store_true');parser.add_argument('--output',type=Path,default=ROOT/'build/phase88a/benchmark.json');args=parser.parse_args()
    from diyilc.visual_review import VisualCandidate
    cases=[('authored-lm386',FIXTURES/'lm386-fragment.svg',FIXTURES/'lm386-fragment.oracle.json'),
           ('real-opamp-validation',FIXTURES/'opamp-public-domain.jpg',FIXTURES/'opamp-public-domain.oracle.json')]
    if args.local_source:cases.insert(0,('private-lm386',args.local_source,FIXTURES/'local-lm386.oracle.json'))
    if args.evaluate_holdout:cases.append(('heldout-summing-amplifier',FIXTURES/'summing-amplifier.svg',FIXTURES/'summing-amplifier.oracle.json'))
    results={};folder=args.output.parent/'bench-workers'
    for name,path,oracle_path in cases:
        result,doc=worker(path,folder/name)
        if doc:
            cs=[VisualCandidate.model_validate(c) for c in doc['candidates']];oracle=json.loads(oracle_path.read_text())
            result.update(score(cs,oracle));result['source_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            result['explicit_numeric_ic_labels']={c.reference:sorted(p for p in c.pins if p.isdigit()) for c in cs if c.kind=='ic' and c.reference}
            if name=='private-lm386':
                result['mask_comparison']=masks(doc,folder/name)
                baseline=args.output.parent/'lm386-baseline.json'
                if baseline.exists():
                    old=json.loads(baseline.read_text());assert old['sha256']==result['source_sha256']
                    result['unmodified_baseline']={**score([VisualCandidate.model_validate(c) for c in old['components']],oracle),
                        'seconds':old['elapsed_seconds'],'initial_contour_component_queue':old['contour_component_queue']}
        results[name]=result;print(name,json.dumps(result,ensure_ascii=True)[:1500],flush=True)
    # Existing real-world examples remain recorded failed/partial cases, not hidden.
    for path in sorted((ROOT/'tests/fixtures/net_real').glob('*.png')):
        result,doc=worker(path,folder/path.stem)
        if doc:
            cs=[VisualCandidate.model_validate(c) for c in doc['candidates']]
            result.update(component_proposals=sum(c.category=='component' for c in cs),
                referenced_components=[(c.reference,c.kind,c.value) for c in cs if c.reference],automatic_confirmations=sum(c.state=='CONFIRMED' for c in cs),
                full_accuracy_scored=False,reason='Existing corpus lacks complete independent component-localization annotations; no full accuracy percentage claimed')
        results[path.stem]=result;print(path.stem,json.dumps(result,ensure_ascii=True)[:800],flush=True)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':main()
