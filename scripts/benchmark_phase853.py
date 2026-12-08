"""Reproducible offline evaluation; independent annotations never enter recognition.
The separately reported assisted wire test supplies reviewed source geometry only.
"""
import json,time,sys,base64,subprocess,tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication
from diyilc.visual_document import analyze
from diyilc.recognition import recognize
from diyilc.net_trace import trace
from diyilc.visual_review import VisualCandidate
from diyilc.schematic_import import Union

ROOT=Path(__file__).resolve().parents[1]
CORPUS=ROOT/'tests/fixtures/net_real'

def partitions(candidates):
    union=Union();terminals=[]
    for c in candidates:
        if c.category=='component':
            for pin in c.pins:terminals.append((c.id,pin));union.find((c.id,pin))
    for c in candidates:
        if c.category=='path' and len(c.endpoints)==2:union.join(*c.endpoints)
    groups={}
    for endpoint in terminals:groups.setdefault(union.find(endpoint),[]).append(':'.join(endpoint))
    return sorted(sorted(g) for g in groups.values())

def assisted_npn():
    entry=json.loads((CORPUS/'annotations.json').read_text())['npn_cc0']
    raw=(CORPUS/'npn_cc0.png').read_bytes();document=analyze(raw,'.png',0,{})
    sx=document['width']/entry['dimensions'][0];sy=document['height']/entry['dimensions'][1];seeds=[]
    for item in entry['reviewed_components']:
        x,y,w,h=item['bounds'];pins={k:(p[0]*sx,p[1]*sy) for k,p in item['pins'].items()}
        seeds.append(VisualCandidate(id=item['reference'],reference=item['reference'],kind=item['kind'],state='CONFIRMED',pins=pins,functions={p:'unknown' for p in pins},evidence={'body_bounds':(x*sx,y*sy,w*sx,h*sy)}))
    candidates,stats=trace(document,seeds,[],'independent-npn',False,False)
    expected=sorted(sorted(n) for n in entry['expected_nets']);actual=partitions(candidates)
    def pairs(groups):
        return {tuple(sorted((a,b))) for group in groups for i,a in enumerate(group) for b in group[i+1:]}
    proposed=pairs(actual);truth=pairs(expected)
    return {'scope':'Assisted wire stage; independently annotated symbol regions and terminals supplied, no expected net supplied','expected_partitions':expected,'proposed_partitions':actual,'partition_match':actual==expected,'correct_proposed_terminal_pairs':len(proposed&truth),'incorrect_proposed_terminal_pairs':len(proposed-truth),'missed_terminal_pairs':len(truth-proposed),'terminal_attachment_count':len(stats['terminal_attachments']),'automatic_confirmations':0,'elapsed_seconds':stats['elapsed_seconds']}

def run(output):
    app=QApplication.instance() or QApplication([]);results=[]
    manifest=json.loads((CORPUS/'manifest.json').read_text())
    for source in [*manifest['sources'], {'id':'fender_tonestack_cc0','recognition_input':manifest['existing_fender']['path'],'split':'development'}]:
        path=CORPUS/source['recognition_input']
        if not path.exists():path=ROOT/source['recognition_input']
        started=time.monotonic()
        with tempfile.TemporaryDirectory(prefix='net-benchmark-',dir=ROOT/'build') as folder:
            folder=Path(folder);request=folder/'request.json';response=folder/'response.json'
            request.write_text(json.dumps({'source':base64.b64encode(path.read_bytes()).decode(),'suffix':path.suffix,'recognition':True,'auto_trace':True,'ocr':True}))
            try:
                process=subprocess.run([sys.executable,'-m','diyilc.visual_worker',str(request),str(response)],timeout=35,capture_output=True)
                payload=json.loads(response.read_text())
                if not payload['success']:raise ValueError(payload.get('error'))
                d=payload['document'];cs=d['candidates'];stats=d['auto_trace']
                results.append({'id':source['id'],'split':source['split'],'components_proposed':sum(c['category']=='component' for c in cs),'observed_segments':stats['observed_segments'],'terminal_attachments':len(stats['terminal_attachments']),'two_terminal_path_proposals':sum(c['category']=='path' and len(c['endpoints'])==2 for c in cs),'automatic_confirmations':0,'worker_seconds':d['worker_elapsed_seconds'],'peak_working_set_bytes':d['worker_peak_working_set_bytes'],'complete_unassisted_reconstruction':False,'failure':'Full reviewed reconstruction unavailable; symbol/terminal localization and unresolved image fragments remain','accuracy':None,'accuracy_reason':'No complete independently annotated graph for this unassisted run; counts are not accuracy'})
            except Exception as exc:results.append({'id':source['id'],'failure':str(exc),'complete_unassisted_reconstruction':False,'elapsed_seconds':round(time.monotonic()-started,3)})
    result={'scope':'Six licensed real-world cases, five newly acquired; NPN assisted is development data. No broad accuracy claim. Proposed geometry is never confirmed automatically.','real_world':results,'assisted_npn':assisted_npn()}
    Path(output).write_text(json.dumps(result,indent=2)+'\n');return result

if __name__=='__main__':run(sys.argv[1])
