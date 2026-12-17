"""Conservative source-coordinate proposals. Only VisualSession.confirm changes electrical status."""
import base64,hashlib,math,re
from uuid import uuid5,NAMESPACE_URL
from .visual_review import VisualCandidate
from .schematic_values import extract_value
from .schematic_symbols import net_domain

REF=re.compile(r'^(IC|SW|RV|PU|[RCDQUJVTLB])([0-9]+)([A-Z]?)$',re.I)
PART=re.compile(r'^(?:TL\d{3}|NE\d{4}|LM\d{3,4}|2N\d{4}|1N\d{4}|12A[XUT]7|EL84|6L6GC)$',re.I)
SCALAR=re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[pnumkKMGµμRΩΩ]|[eE][+-]?\d+)?\d*\s*(?:[FVHΩΩ]|ohms?)?$',re.I)
KINDS={'R':'resistor','C':'capacitor','D':'diode','Q':'transistor','U':'ic','IC':'ic','J':'mono_jack','V':'tube','T':'transformer','L':'inductor','B':'battery','RV':'potentiometer','SW':'selector','PU':'single_coil_pickup'}
WORDS={'npn':'npn','pnp':'pnp','tube':'tube','triode':'tube','pentode':'pentode','opamp':'opamp','potentio':'potentiometer','mono_jac':'mono_jack','stereo_j':'stereo_jack','humbuck':'humbucker','single_c':'single_coil_pickup','selector':'selector','transform':'transformer'}

def stable_id(source,page,kind,identity):return str(uuid5(NAMESPACE_URL,'DIYILC-recognition-v1:'+source+':'+str(page)+':'+kind+':'+identity))
def bounds(points):
    xs,ys=zip(*points);return (min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys))
def center(box):x,y,w,h=box;return (x+w/2,y+h/2)
def inside(p,box,margin=0):x,y,w,h=box;return x-margin<=p[0]<=x+w+margin and y-margin<=p[1]<=y+h+margin
def reference(text):
    raw=text.strip();match=REF.fullmatch(raw)
    if match:return raw.upper(),match[1].upper(),False
    # OCR confusions remain explicitly ambiguous proposals, never silent corrections.
    match=re.fullmatch(r'(IC|SW|RV|PU|[RCDQUJVTLB])([0-9IlO]+)',raw,re.I)
    if match:
        candidate=match[1].upper()+match[2].replace('I','1').replace('l','1').replace('O','0')
        if re.fullmatch(r'(?:IC|SW|RV|PU|[RCDQUJVTLB])[0-9]+',candidate):return candidate,match[1].upper(),True
    return None

def vectors(document):
    if document['shapes']:
        return [dict(s,index=i) for i,s in enumerate(document['shapes']) if not s.get('curves')]
    return [{'points':p,'primitive':'line','method':'raster Hough','index':i} for i,p in enumerate(document['raster_segments'])]

def body_proposals(document,texts):
    shapes=vectors(document);bodies=[];scale=max(.5,min(2,document['width']/1000))
    for s in shapes:
        p=s['points'];box=bounds(p);x,y,w,h=box
        if len(p)>=5 and math.dist(p[0],p[-1])<1 and 15<=w<=140 and 15<=h<=140:
            corners={(round(a,2),round(b,2)) for a,b in p[:-1]}
            if len(corners)==4:bodies.append({'bounds':box,'kind':'unknown','score':.55,'shapes':[s['index']],'method':'closed electrical block; type unresolved'})
        elif 6<=len(p)<=24 and 20<=w<=120 and 8<=h<=45 and abs(p[0][1]-p[-1][1])<h*.3:
            bodies.append({'bounds':(x,y-5,w,h+10),'kind':'resistor','score':.85,'shapes':[s['index']],'method':'ANSI alternating-stroke geometry'})
    straight=[s for s in shapes if len(s['points'])==2][:1000]
    for i,a in enumerate(straight):
        p,q=a['points'];dx=q[0]-p[0];dy=q[1]-p[1];length=math.hypot(dx,dy)
        if not 18<=length<=90:continue
        for b in straight[i+1:]:
            r,t=b['points'];ex=t[0]-r[0];ey=t[1]-r[1];other=math.hypot(ex,ey)
            if not 18<=other<=90 or abs(dx*ey-dy*ex)>length*other*.05:continue
            ca=((p[0]+q[0])/2,(p[1]+q[1])/2);cb=((r[0]+t[0])/2,(r[1]+t[1])/2);gap=math.dist(ca,cb)
            if not 4*scale<=gap<=18*scale or abs((cb[0]-ca[0])*dx+(cb[1]-ca[1])*dy)>length*5:continue
            def attached(ca,cb):
                for lead in straight:
                    u,v=lead['points'];ux=v[0]-u[0];uy=v[1]-u[1];ll=math.hypot(ux,uy)
                    if ll<8*scale or abs(ux*dx+uy*dy)>ll*length*.15:continue
                    for near,far in ((u,v),(v,u)):
                        if math.dist(near,ca)<=7*scale and (far[0]-ca[0])*(ca[0]-cb[0])+(far[1]-ca[1])*(ca[1]-cb[1])>0:return True
                return False
            ratio=max(length,other)/min(length,other);kind='capacitor' if ratio<1.25 else 'battery' if ratio>1.4 else 'unknown'
            box=bounds([p,q,r,t]);cx,cy=center(box)
            bodies.append({'bounds':(cx-30,cy-30,60,60),'kind':kind,'score':.82 if kind!='unknown' else .4,'attachments_observed':attached(ca,cb) and attached(cb,ca),'shapes':[a['index'],b['index']],'method':'parallel plate geometry; unequal plates' if kind=='battery' else 'parallel plate geometry'})
    if not document['shapes']:
        import cv2,numpy as np
        from PySide6.QtGui import QImage
        image=QImage.fromData(base64.b64decode(document['original_png'])).convertToFormat(QImage.Format.Format_Grayscale8);array=np.frombuffer(image.constBits(),np.uint8).reshape(image.height(),image.bytesPerLine())[:,:image.width()];binary=cv2.threshold(array,170,255,cv2.THRESH_BINARY_INV)[1];contours,_=cv2.findContours(binary,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE);sx=document['width']/image.width();sy=document['height']/image.height()
        for c in contours[:3000]:
            perimeter=cv2.arcLength(c,True);poly=cv2.approxPolyDP(c,.025*perimeter,True);x,y,w,h=cv2.boundingRect(c)
            if len(poly)==4 and 20<w<150 and 20<h<150 and cv2.contourArea(c)>w*h*.8:bodies.append({'bounds':(x*sx,y*sy,w*sx,h*sy),'kind':'unknown','score':.5,'shapes':[],'method':'raster closed contour; type unresolved'})
    return bodies,shapes

def recognize(document,source_hash,ocr_enabled=True,region=None):
    """Returns proposals only. Numerical scores are similarities, not correctness probabilities."""
    from .recognition_ocr import offline_ocr
    texts=[dict(t,original=t['text']) for t in document['texts']]
    ocr_document=document;origin=(0,0)
    if region and not texts:
        # OCR the actual crop at its retained pixel resolution, then translate
        # every word back into original source coordinates for review/Save.
        import cv2,numpy as np
        image=cv2.imdecode(np.frombuffer(base64.b64decode(document['original_png']),np.uint8),cv2.IMREAD_COLOR)
        sx=document['width']/image.shape[1];sy=document['height']/image.shape[0];x,y,w,h=region
        left=max(0,round(x/sx));top=max(0,round(y/sy));right=min(image.shape[1],round((x+w)/sx));bottom=min(image.shape[0],round((y+h)/sy))
        if right<=left or bottom<=top:raise ValueError('Recognition crop is outside source pixels')
        origin=(left*sx,top*sy);crop=image[top:bottom,left:right];encoded=cv2.imencode('.png',crop)[1]
        ocr_document=dict(document,width=(right-left)*sx,height=(bottom-top)*sy,original_png=base64.b64encode(encoded).decode())
    ocr=offline_ocr(ocr_document,ocr_enabled and not texts)
    if region and not texts:
        ocr['source_region']=region
        for word in ocr['words']:
            wx,wy=word['position'];word['position']=(wx+origin[0],wy+origin[1])
            if 'bounds' in word:
                wx,wy,ww,wh=word['bounds'];word['bounds']=(wx+origin[0],wy+origin[1],ww,wh)
    if not texts:texts=[dict(t,original=t['text']) for t in ocr['words']]
    native=body_proposals(document,texts)
    labeled_blocks=bool(native and any(body['method'].startswith(('closed electrical block','raster closed contour')) and
        any(inside(t['position'],body['bounds']) and any(t['text'].lower().startswith(word) for word in WORDS) for t in texts)
        for body in native[0]))
    if not labeled_blocks:
        from .recognition_components import raster_components
        candidates,stats=raster_components(document,texts,source_hash,reference,PART,stable_id,region)
        stats['ocr']={k:v for k,v in ocr.items() if k!='words'}
        return candidates,stats
    bodies,shapes=native;page=document['page'];candidates=[];used=set();owner_records=[]
    if sum(len(s['points']) for s in shapes)>12000:raise ValueError('Recognition geometry exceeds 12000 points; crop or use manual tools')
    references=[(t,reference(t['text'])) for t in texts if reference(t['text'])][:300]
    # Body evidence, text orientation/placement and kind compatibility all constrain ownership.
    for text,(ref,prefix,repaired) in references:
        rx,ry=text['position'];ranked=[]
        for body in bodies:
            cx,cy=center(body['bounds']);cost=abs(cx-(rx+25))+.65*abs(cy-(ry+65))
            if -10<cy-ry<140 and abs(cx-(rx+25))<75:ranked.append((cost,body))
        ranked.sort(key=lambda v:v[0])
        if not ranked and document['shapes']:continue
        if not ranked:
            # A reference is evidence of a region, never sufficient symbol proof.
            # Keep unsupported image regions editable rather than dropping text.
            ranked=[(200,{'bounds':(rx,ry+35,60,60),'kind':'unknown','score':.2,'shapes':[],'method':'reference-anchored search region; symbol unresolved'})]
        body=ranked[0][1];box=body['bounds'];cx,cy=center(box)
        if region and not inside((cx,cy),region):continue
        if any(math.dist(center(c.bounds),(cx,cy))<12 for c in candidates if c.category=='component'):continue
        kind=body['kind'] if body['kind']!='unknown' else KINDS[prefix]
        template_matches=[]
        if not body['shapes'] and not document['shapes']:
            import cv2,numpy as np
            from .symbol_templates import match_symbol
            image=cv2.imdecode(np.frombuffer(base64.b64decode(document['original_png']),np.uint8),cv2.IMREAD_GRAYSCALE)
            sx=image.shape[1]/document['width'];sy=image.shape[0]/document['height']
            x,y,w,h=box;left=max(0,round((x-22)*sx));top=max(0,round((y-10)*sy));right=min(image.shape[1],round((x+w+22)*sx));bottom=min(image.shape[0],round((y+h+10)*sy))
            crop=image[top:bottom,left:right]
            if crop.size:
                template_matches=match_symbol((crop<140).astype(np.uint8)*255)
                if template_matches and template_matches[0]['score']>.86 and (len(template_matches)<2 or template_matches[0]['score']-template_matches[1]['score']>.08):kind=template_matches[0]['kind']
                else:kind='unknown'
        inner=[t for t in texts if inside(t['position'],box,5)]
        for t in inner:
            for word,meaning in WORDS.items():
                if t['text'].lower().startswith(word):kind=meaning
        if prefix=='C' and any(t['text']=='+' and math.dist(t['position'],(cx,cy))<65 for t in texts):kind='polarized_capacitor'
        key=stable_id(source_hash,page,'component',ref)
        c=VisualCandidate(id=key,page=page,bounds=(box[0]-24,box[1]-35,box[2]+48,box[3]+55),reference=ref,kind=kind,method='recognition: '+body['method'],confidence=body['score'],evidence={'body_bounds':box,'body_family':body['kind'],'source_reference_text':text['original'],'body_geometry_indices':body['shapes'],'text_method':text['method'],'similarity_not_probability':True})
        if template_matches:c.evidence['template_alternatives']=template_matches[:4]
        if kind=='unknown':c.unresolved.append('Symbol geometry unresolved; reference prefix is only a hint')
        if repaired:c.unresolved.append('OCR reference substitution requires review: '+text['original']+' → '+ref)
        value_rank=[]
        for t in texts:
            tx,ty=t['position'];value=t['text'].strip()
            if t is text or reference(value) or not (-8<=ty-ry<=45) or abs(tx-rx)>110:continue
            number,unit=extract_value(value,kind if kind!='unknown' else KINDS[prefix])
            compatible=number is not None or bool(PART.fullmatch(value)) or (kind in ('mono_jack','stereo_jack') or prefix=='J') and value.lower() in ('input','output','audio') or kind in ('tube','humbucker','single_coil_pickup','selector') and value.lower() in ('triode','two coils','selector')
            if compatible:
                score=abs(tx-rx)+abs((ty-ry)-18)*1.4;value_rank.append((score,t))
        value_rank.sort(key=lambda v:v[0]);c.evidence['value_assignments']=[{'text':t['original'],'position':t['position'],'cost':round(score,3)} for score,t in value_rank[:3]]
        if value_rank:
            c.value=value_rank[0][1]['text'];owner_records.append({'component':ref,'value':c.value,'alternatives':c.evidence['value_assignments']})
            if len(value_rank)>1 and value_rank[1][0]-value_rank[0][0]<8 and value_rank[1][1]['text']!=c.value:c.unresolved.append('Competing value ownership assignments')
        elif kind not in ('ground','chassis_ground','protective_earth'):c.unresolved.append('Value/part text not resolved')
        # Only observed short leads and explicit labels supply source pin IDs.
        anchors=[]
        for s in shapes:
            if len(s['points'])!=2:continue
            a,b=s['points'];length=math.dist(a,b)
            if not 5<=length<=45:continue
            for inner_point,outer in ((a,b),(b,a)):
                if inside(inner_point,box,3) and not inside(outer,box,3):
                    if not any(math.dist(outer,p)<5 for p in anchors):anchors.append(tuple(outer))
        for i,p in enumerate(sorted(anchors)):
            labels=[]
            for t in texts:
                value=t['text'].strip();tx,ty=t['position']
                explicit=bool(re.fullmatch(r'\d{1,3}|tip|ring|sleeve|case|coil_[ab]_(?:start|finish)|shield|pole_[ab]_(?:common|throw_[123])',value,re.I))
                if explicit and abs(tx-(p[0]-15))<28 and abs(ty-(p[1]-5))<20:labels.append((abs(tx-(p[0]-15))+2*abs(ty-(p[1]-5)),value,t))
            labels.sort(key=lambda v:v[0]);pin=labels[0][1] if labels else 'source_'+str(i+1)
            if pin in c.pins:c.unresolved.append('Competing explicit pin label '+pin);pin='source_'+str(i+1)
            c.pins[pin]=p;c.functions[pin]=pin if not pin.isdigit() and not pin.startswith('source_') else 'unknown'
            c.evidence.setdefault('terminal_proposals',[]).append({'id':pin,'position':p,'method':'explicit label + observed lead endpoint' if labels else 'source-local geometric endpoint; not manufacturer numbering','label_alternatives':[v[1] for v in labels[:3]]})
        if not document['shapes']:
            for t in texts:
                label=t['text'].strip();tx,ty=t['position']
                if not re.fullmatch(r'[1-9][0-9]?|tip|sleeve|ring|case',label):continue
                p=(tx+12,ty+3)
                if math.dist(p,(cx,cy))>85 or inside(p,box,-5):continue
                if label in c.pins:continue
                # Label-assisted positions are still flagged for review; never
                # supply a manufacturer pin order or auto-confirm a raster pin.
                if any(math.dist(p,point)<18 for sh in shapes for point in sh['points']):
                    c.pins[label]=p;c.functions[label]='unknown'
                    c.evidence.setdefault('terminal_proposals',[]).append({'id':label,'position':p,'method':'OCR label near visible line endpoint; requires correction/review'})
        if kind in ('resistor','capacitor','polarized_capacitor') and len(c.pins)>2:
            c.evidence['competing_contacts']=c.evidence.pop('terminal_proposals',[])
            c.pins.clear();c.functions.clear()
            c.unresolved.append('More than two contact candidates. Check for a crossing or tapped part.')
        if not document['shapes']:c.unresolved.append('Review raster terminal locations and explicit pin labels')
        if not c.pins:c.unresolved.append('No reliable terminal attachments detected')
        if kind in ('battery','polarized_capacitor'):
            plus=[t for t in texts if t['text']=='+' and math.dist(t['position'],(cx,cy))<65]
            from .terminal_evidence import polarity
            roles=polarity(c.pins,[t['position'] for t in plus])
            if roles:c.functions.update(roles)
            elif len(c.pins)==2:c.unresolved.append('Polarity requires explicit source review')
        if kind in ('npn','pnp','transistor','tube','ic','opamp') and any(v=='unknown' for v in c.functions.values()):c.unresolved.append('Review active-device terminal functions; no physical pin order inferred')
        candidates.append(c);used.update(body['shapes'])
    if not references:
        # Unreferenced standard plates remain proposals, with no invented R/C IDs.
        for i,body in enumerate(bodies[:100]):
            if not body.get('attachments_observed') or body['kind']=='unknown' or any(math.dist(center(body['bounds']),center(c.bounds))<20 for c in candidates):continue
            if region and not inside(center(body['bounds']),region):continue
            candidates.append(VisualCandidate(id=stable_id(source_hash,page,'unreferenced',repr(body['bounds'])),page=page,bounds=body['bounds'],kind=body['kind'],method='recognition: '+body['method'],unresolved=['No explicit reference; assign a reviewed source identity','Review terminal locations and value ownership'],evidence={'body_bounds':body['bounds'],'body_geometry_indices':body['shapes'],'requires_user_acceptance':True}))
    # Associate explicit named references with terminals, preserving domains and ambiguity.
    assignments={}
    excluded={c.reference for c in candidates}|{c.value for c in candidates}
    for c in candidates:
        for pin,p in c.pins.items():
            options=[]
            for t in texts:
                label=t['text'].strip();tx,ty=t['position']
                if not document['texts']:
                    from .net_trace import SEMANTICS
                    if label not in SEMANTICS:continue
                if label in excluded or PART.fullmatch(label) or reference(label):continue
                if not re.fullmatch(r'(?:[+-]?\d+V|GND[A-Z]*|AGND|DGND|CHASSIS|PE|VREF|VCC|VDD|VSS|[A-Z][A-Z_]{2,20}|B\+)',label):continue
                if label in ('NPN','PNP','INPUTS','OUTPUTS'):continue
                cost=abs(tx-(p[0]-10))+2*abs(ty-(p[1]+23))
                if abs(tx-(p[0]-10))<32 and abs(ty-(p[1]+23))<16:options.append((cost,label,t))
            options.sort(key=lambda v:v[0])
            if options:
                label=options[0][1];domain=net_domain(label);assignments.setdefault((domain,label),[]).append((c.id,pin,p,options))
    for (domain,label),members in assignments.items():
        for first,second in zip(members,members[1:]):
            key=stable_id(source_hash,page,'named-net',label+':'+first[0]+first[1]+':'+second[0]+second[1])
            ambiguous=any(len(m[3])>1 and m[3][1][0]-m[3][0][0]<6 and m[3][1][1]!=label for m in (first,second))
            candidates.append(VisualCandidate(id=key,category='path',page=page,points=[first[2],second[2]],endpoints=[(first[0],first[1]),(second[0],second[1])],net_name=label,domain=domain,method='recognition: explicit named-net references (not a straight observed wire)',confidence=.8,unresolved=['Competing terminal label ownership'] if ambiguous else [],evidence={'labels':[m[3][0][2] for m in (first,second)],'requires_user_acceptance':True}))
    candidates=candidates[:1000]
    candidates.extend(conductor_proposals(document,shapes,candidates,used,source_hash))
    for i,t in enumerate(texts[:3000]):
        x,y=t['position'];candidates.append(VisualCandidate(id=stable_id(source_hash,page,'text',str(i)+':'+t['original']),category='text',page=page,bounds=t.get('bounds',(x,y-12,max(8,len(t['original'])*6),15)),text=t['original'],method='recognition: '+t['method'],evidence={'original_text':t['original'],'source_position':t['position'],'ownership_candidates':[c.id for c in candidates if c.category=='component' and any(v['text']==t['original'] for v in c.evidence.get('value_assignments',[]))]}))
    for c in candidates:
        if c.category!='component':continue
        c.evidence.setdefault('recognition_evidence',{'ocr':{'text':c.evidence.get('source_reference_text',''),'method':c.evidence.get('text_method','')},'reference':{'text':c.reference,'convention_not_proof':True},'geometry':{'kind':c.evidence.get('body_family','unknown'),'bounds':c.evidence.get('body_bounds',c.bounds),'method':c.method},'value':{'text':c.value,'alternatives':c.evidence.get('value_assignments',[])},'terminals':c.evidence.get('terminal_proposals',[]),'conductive_paths':[]})
        hint=reference(c.reference)
        if hint and c.evidence.get('body_family','unknown')!='unknown':
            from .recognition_components import compatible
            if not compatible(KINDS[hint[1]],c.evidence['body_family']):
                c.evidence.setdefault('conflicts',[]).append({'source':'reference versus geometry','reference_family':KINDS[hint[1]],'geometry_family':c.evidence['body_family']})
                c.unresolved.append('CONFLICTING CLASSIFICATION: independent reference and geometry evidence')
    return candidates,{'ocr':{k:v for k,v in ocr.items() if k!='words'},'text_words':texts,'ownership':owner_records,'component_proposals':sum(c.category=='component' for c in candidates),'connection_proposals':sum(c.category=='path' for c in candidates),'automatic_confirmations':0,'region':region}

def junction_evidence(document,point):
    """Conservative local dot test. A crossing alone or hollow circle is insufficient."""
    circles=[v for v in document['shapes'] if v['primitive']=='circle' and 2<=max(bounds(v['points'])[2:])<=8 and math.dist(center(bounds(v['points'])),point)<2]
    evidence={'classification':'UNRESOLVED','native_dot_count':len(circles),'requires_user_acceptance':True}
    if not document.get('original_png'):return evidence
    import cv2,numpy as np
    image=cv2.imdecode(np.frombuffer(base64.b64decode(document['original_png']),np.uint8),cv2.IMREAD_GRAYSCALE)
    sx=image.shape[1]/document['width'];sy=image.shape[0]/document['height'];x=round(point[0]*sx);y=round(point[1]*sy)
    radius=max(2,round((max(bounds(circles[0]['points'])[2:])/2 if circles else 3)*min(sx,sy)))
    if x-radius<0 or y-radius<0 or x+radius>=image.shape[1] or y+radius>=image.shape[0]:return evidence
    yy,xx=np.ogrid[-radius:radius+1,-radius:radius+1];mask=(xx*xx+yy*yy<=radius*radius*.75)
    crop=image[y-radius:y+radius+1,x-radius:x+radius+1];density=float((crop[mask]<100).mean());evidence['local_core_ink_density']=round(density,4)
    # Native circle plus a filled local core: both are required. Raster-only
    # enlarged crossings can still be scanning artifacts and remain unresolved.
    if circles and density>.9:evidence['classification']='LIKELY CONNECTED'
    return evidence


def conductor_proposals(document,shapes,components,used,source_hash):
    """Exact endpoint continuity only. Interiors/crossings/gaps never implicitly join."""
    from .schematic_import import Union
    from collections import deque
    page=document['page'];union=Union();segments=[];output=[];adj={}
    bodies=[c.evidence['body_bounds'] for c in components if c.category=='component']
    for s in shapes:
        if s['index'] in used:continue
        for a,b in zip(s['points'],s['points'][1:]):
            a,b=tuple(a),tuple(b)
            if any(inside(a,box,3) or inside(b,box,3) for box in bodies):continue
            if math.dist(a,b)<3:continue
            segments.append((a,b));union.join(a,b);adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
    groups={}
    for c in components:
        if c.category!='component':continue
        for pin,p in c.pins.items():
            if p in adj:groups.setdefault(union.find(p),[]).append((c.id,pin,p))
    terminal_positions={p for members in groups.values() for key,pin,p in members}
    branch_evidence={p:junction_evidence(document,p) for p,neighbors in adj.items() if len(set(neighbors))>2 and p not in terminal_positions}
    ambiguous={p for p,e in branch_evidence.items() if e['classification']!='LIKELY CONNECTED'}
    for point in sorted(ambiguous)[:100]:
        output.append(VisualCandidate(id=stable_id(source_hash,page,'branch',repr(point)),category='junction',page=page,points=[point],state='UNRESOLVED',method='recognition: coincident segment endpoints require junction evidence',unresolved=['UNRESOLVED branch/crossing: explicit dot or reviewed routing decision required'],evidence={'classification':'UNRESOLVED','incident_segments':[(point,p) for p in adj[point]],'requires_user_acceptance':True}))
    existing={frozenset(c.endpoints) for c in components if c.category=='path'}
    for members in groups.values():
        for first,second in zip(members,members[1:]):
            if frozenset((first[:2],second[:2])) in existing:continue
            queue=deque([first[2]]);previous={first[2]:None}
            while queue and second[2] not in previous:
                p=queue.popleft()
                if p in ambiguous:continue
                for q in adj[p]:
                    if q not in previous:previous[q]=p;queue.append(q)
            if second[2] not in previous:continue
            route=[];p=second[2]
            while p is not None:route.append(p);p=previous[p]
            route.reverse();key=stable_id(source_hash,page,'conductor',repr((first[:2],second[:2])))
            output.append(VisualCandidate(id=key,category='path',page=page,points=route,endpoints=[first[:2],second[:2]],method='recognition: exact observed conductor endpoints; no gap bridging',confidence=.8,evidence={'source_segments':route,'requires_user_acceptance':True}))
    for point,evidence in branch_evidence.items():
        if point in ambiguous:continue
        routes=[c.id for c in output if c.category=='path' and point in c.points]
        if len(routes)>=2:
            output.append(VisualCandidate(id=stable_id(source_hash,page,'dot-branch',repr(point)),category='junction',page=page,points=[point],routes=routes,decision='connected',method='recognition: filled-dot branch evidence; user acceptance required',evidence=evidence))
    # Record intersections between proposed conductor routes as decisions, never net unions.
    paths=[c for c in [*components,*output] if c.category=='path' and not c.net_name][:200]
    for i,a in enumerate(paths):
        for b in paths[i+1:]:
            if set(a.endpoints)&set(b.endpoints):continue
            for p,q in zip(a.points,a.points[1:]):
                for r,s in zip(b.points,b.points[1:]):
                    dx=q[0]-p[0];dy=q[1]-p[1];ex=s[0]-r[0];ey=s[1]-r[1];det=dx*ey-dy*ex
                    if abs(det)<1e-8:continue
                    t=((r[0]-p[0])*ey-(r[1]-p[1])*ex)/det;u=((r[0]-p[0])*dy-(r[1]-p[1])*dx)/det
                    if not (0<t<1 and 0<u<1):continue
                    point=(p[0]+t*dx,p[1]+t*dy);evidence=junction_evidence(document,point);connected=evidence['classification']=='LIKELY CONNECTED'
                    key=stable_id(source_hash,page,'intersection',repr((a.id,b.id,point)))
                    output.append(VisualCandidate(id=key,category='crossing',page=page,points=[point],routes=[a.id,b.id],decision='connected' if connected else 'unknown',method='recognition: local filled-dot evidence' if connected else 'recognition: crossing without decisive junction evidence',unresolved=[] if connected else ['UNRESOLVED crossing: no automatic electrical connection'],evidence=evidence))
    return output
