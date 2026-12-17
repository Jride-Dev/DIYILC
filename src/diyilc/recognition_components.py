"""Reference/value ownership and conflicts independent of raster body detection."""
import math
import re
from .visual_review import VisualCandidate
from .schematic_values import extract_value


FAMILIES={'resistor':'resistance','potentiometer':'resistance','variable_resistor':'resistance',
          'capacitor':'capacitance','polarized_capacitor':'capacitance','ic':'integrated circuit',
          'opamp':'integrated circuit','audio_amplifier':'integrated circuit',
          'mono_jack':'connector','pin_header':'connector'}

def compatible(a,b):return a==b or FAMILIES.get(a,a)==FAMILIES.get(b,b)

def value_family(text,part):
    if part.fullmatch(text.strip()):return 'ic'
    for kind in ('capacitor','resistor','battery'):
        number,unit=extract_value(text,kind)
        if number is None:continue
        if kind=='capacitor' and re.search(r'[fFµμunp]\s*$',text):return kind
        if kind=='resistor' and re.search(r'(?:[rRkKMΩΩ]|ohms?)\s*\d*$',text):return kind
        if kind=='battery' and re.search(r'[vV]$',text):return kind
    return None

def rect_gap(a,b):
    x,y,w,h=a;u,v,s,t=b
    return math.hypot(max(x-u-s,u-x-w,0),max(y-v-t,v-y-h,0))

def token_box(t):
    x,y=t['position'];return t.get('bounds',(x,y-12,max(8,len(t['text'])*6),15))

def raster_components(document,texts,source_hash,reference,part,stable_id,region=None):
    from .recognition_geometry import detect_geometry
    from .recognition import KINDS,inside,center
    bodies,geometry_stats=detect_geometry(document)
    text_regions=[]
    for t in texts:
        if reference(t['text']) or value_family(t['text'],part) or re.fullmatch(r'\d{1,2}',t['text'].strip()):text_regions.append(token_box(t))
    geometry_text_conflicts=[]
    retained=[]
    for body in bodies:
        x,y,w,h=body['bounds']
        covered=any(max(0,min(x+w,a+c)-max(x,a))*max(0,min(y+h,b+d)-max(y,b))>w*h*.65
                    and min(w,h)<max(c,d)*1.2 for a,b,c,d in text_regions)
        if covered and body['kind']!='ic':geometry_text_conflicts.append(body)
        else:retained.append(body)
    bodies=retained
    geometry_stats['text_geometry_conflicts']=geometry_text_conflicts
    raw_refs=[(i,t,reference(t['text'])) for i,t in enumerate(texts) if reference(t['text'])][:300]
    refs=[];duplicate_tokens={}
    for entry in raw_refs:
        i,t,ref=entry
        same=next((old for old in refs if old[2][0]==ref[0] and math.dist(center(token_box(old[1])),center(token_box(t)))<max(token_box(t)[3],token_box(old[1])[3])*.6),None)
        if same:duplicate_tokens.setdefault(same[0],[]).append({'token':i,**t})
        else:refs.append(entry)
    scale=sorted([max(6,min(token_box(t)[2:])) for _,t,_ in refs] or [15])[len(refs)//2 if refs else 0]
    values=[(i,t,value_family(t['text'],part)) for i,t in enumerate(texts) if value_family(t['text'],part)]
    # Joint reference/body alternatives use boundary distance, not a fixed offset.
    edges=[];alternatives={}
    for i,text,(ref,prefix,repaired) in refs:
        hint=KINDS[prefix];options=[]
        for index,body in enumerate(bodies):
            gap=rect_gap(token_box(text),body['bounds'])/scale
            if gap>5:continue
            mismatch=not compatible(hint,body['kind'])
            cost=gap+(1.75 if mismatch else 0)
            options.append({'body':index,'cost':round(cost,4),'kind':body['kind'],
                            'bounds':body['bounds'],'compatible_with_reference':not mismatch})
            edges.append((cost,i,index))
        alternatives[i]=sorted(options,key=lambda o:o['cost'])[:4]
    assigned_refs={};assigned_bodies={}
    for cost,i,index in sorted(edges):
        if i not in assigned_refs and index not in assigned_bodies:
            assigned_refs[i]=index;assigned_bodies[index]=i
    components=[];claims={};page=document['page']
    for i,text,(ref,prefix,repaired) in refs:
        index=assigned_refs.get(i);body=bodies[index] if index is not None else None
        box=body['bounds'] if body else token_box(text)
        if region and not inside(center(box),region):continue
        hint=KINDS[prefix];kind=body['kind'] if body else 'unknown';conflicts=[]
        if body and not compatible(hint,kind):conflicts.append({'source':'reference versus geometry','reference_family':hint,'geometry_family':kind})
        repeated=sum(r[2][0]==ref for r in refs)>1
        key=stable_id(source_hash,page,'component',ref+('@'+str(i) if repeated else ''))
        evidence={'body_bounds':box,'body_geometry_indices':[],
                  'recognition_evidence':{'ocr':{'token':i,**text},'reference':{'text':ref,'hint':hint,'alternatives':['tube','dc_source','ac_source'] if prefix=='V' else [hint],'convention_not_proof':True},
                    'geometry':body,'value':None,'terminals':[],'conductive_paths':[]},
                  'reference_assignments':alternatives.get(i,[]),'conflicts':conflicts,
                  'similarity_not_probability':True,'requires_user_acceptance':True,
                  'source_reference_text':text['text'],'text_method':text.get('method','source text'),
                  'duplicate_text_alternatives':duplicate_tokens.get(i,[]),
                  'device_identity':{'source_unit':ref,'device_reference':re.sub(r'(?<=\d)[A-Z]$','',ref) if hint=='ic' else ref,'physical_package':None}}
        c=VisualCandidate(id=key,reference=ref,kind=kind,page=page,bounds=box,
            method='recognition: '+(body['method'] if body else 'reference text only; geometry unresolved'),evidence=evidence)
        if not body:c.unresolved.append('Symbol geometry unresolved; reference convention is only supporting evidence')
        if repaired:c.unresolved.append('OCR reference substitution requires review: '+text['text'])
        if repeated:c.unresolved.append('Duplicate source reference at distinct regions; resolve identity explicitly')
        if conflicts:c.unresolved.append('CONFLICTING CLASSIFICATION: reference and geometry disagree')
        if len(alternatives.get(i,[]))>1 and alternatives[i][1]['cost']-alternatives[i][0]['cost']<.5:
            c.unresolved.append('Competing symbol-body ownership; review alternatives')
        claims[i]=key;components.append((c,i,body,hint))
    # One text token has at most one proposed owner. Losing options stay visible.
    value_edges=[]
    for c,ref_index,body,hint in components:
        options=[];ref_box=token_box(texts[ref_index]);family=c.kind if c.kind!='unknown' else hint
        for vi,t,vkind in values:
            gap=rect_gap(ref_box,token_box(t))/scale
            if gap>3.5:continue
            body_gap=rect_gap(c.evidence['body_bounds'],token_box(t))/scale
            if body_gap>6:continue
            mismatch=not compatible(family,vkind)
            # Bare resistance notation also supports potentiometers.
            cost=gap+body_gap*.2+(3 if mismatch else 0)
            options.append({'token':vi,'text':t['text'],'bounds':token_box(t),'family':vkind,'cost':round(cost,4),'compatible':not mismatch})
            value_edges.append((cost,c.id,vi,vkind))
        c.evidence['value_assignments']=sorted(options,key=lambda v:v['cost'])[:4]
    byid={c.id:c for c,_,_,_ in components};value_owners={};used_components=set()
    for cost,key,vi,vkind in sorted(value_edges):
        if vi in claims or key in used_components:continue
        c=byid[key];t=texts[vi];claims[vi]=key;used_components.add(key);value_owners[vi]=key;c.value=t['text']
        c.evidence['recognition_evidence']['value']={'token':vi,**t,'family_hint':vkind}
        if c.kind!='unknown' and not compatible(c.kind,vkind):
            c.evidence['conflicts'].append({'source':'value versus geometry','value_family':vkind,'geometry_family':c.kind})
            c.unresolved.append('CONFLICTING CLASSIFICATION: value and geometry disagree')
    for c,_,body,hint in components:
        if not c.value:c.unresolved.append('Value/part ownership unresolved')
        points=body['terminals'] if body else []
        if len(points)>16:points=points[:16];c.unresolved.append('Too many terminal attachments; review geometry')
        pin_edges=[]
        for n,p in enumerate(points):
            for ti,t in enumerate(texts):
                if ti in claims or not re.fullmatch(r'\d{1,2}|tip|ring|sleeve|shield|case',t['text'].strip(),re.I):continue
                gap=rect_gap((p[0],p[1],0,0),token_box(t))
                if gap<scale*1.25:pin_edges.append((gap,n,ti))
        labels={};used_labels=set()
        for gap,n,ti in sorted(pin_edges):
            if n not in labels and ti not in claims and texts[ti]['text'] not in used_labels:
                labels[n]=ti;claims[ti]=c.id;used_labels.add(texts[ti]['text'])
        for n,p in enumerate(points):
            ti=labels.get(n);pin=texts[ti]['text'].strip() if ti is not None else 'source_'+str(n+1)
            c.pins[pin]=tuple(p);c.functions[pin]='unknown'
            c.evidence['recognition_evidence']['terminals'].append({'id':pin,'position':p,'label':texts[ti] if ti is not None else None,
                  'method':'observed body attachment; explicit source label' if ti is not None else 'observed source-local attachment; no physical pin number inferred'})
        c.evidence['terminal_proposals']=c.evidence['recognition_evidence']['terminals']
        if c.kind in ('resistor','capacitor'):
            c.functions={pin:'passive' for pin in c.pins}
        if not c.pins:c.unresolved.append('No reliable source terminal localization')
        elif c.kind in ('ic','opamp','audio_amplifier'):
            c.unresolved.append('Review explicit IC pin labels/functions; physical package unidentified')
        c.evidence['ranking']={'independent_support':sum(bool(v) for v in (body,c.reference,c.value,c.pins)),
                               'conflicting':bool(c.evidence['conflicts']),'not_a_probability':True}
    output=[c for c,_,_,_ in components]
    from .terminal_evidence import enrich
    enrich(document,output)
    # Connector captions describe the load, never an electrical net name.
    connectors=[c for c in output if c.kind in ('pin_header','mono_jack','connector')]
    for t in texts:
        if not re.search(r'\b(?:speaker|input|output)\b',t['text'],re.I):continue
        owners=[c for c in connectors if math.dist(center(c.bounds),center(token_box(t)))<max(c.bounds[2:])*2]
        if len(owners)==1:owners[0].evidence['port_caption']=t
    for index,body in enumerate(bodies):
        if index in assigned_bodies:continue
        if region and not inside(center(body['bounds']),region):continue
        # Independently observed bodies without reference stay inspectable, not verified.
        anonymous_pins={'source_'+str(n+1):tuple(p) for n,p in enumerate(body['terminals'])}
        output.append(VisualCandidate(id=stable_id(source_hash,page,'geometry',repr(body['bounds'])),page=page,
            bounds=body['bounds'],kind=body['kind'],method='recognition: unowned '+body['method'],
            pins=anonymous_pins,functions={p:'unknown' for p in anonymous_pins},
            unresolved=['No reviewed reference/value/terminal assignment'],evidence={'body_bounds':body['bounds'],
             'recognition_evidence':{'geometry':body},'region_class':'POSSIBLE COMPONENT','requires_user_acceptance':True}))
    from .terminal_evidence import find_controls
    find_controls(document,output,texts)
    for box in document.get('raster_regions',[])[:100]:
        output.append(VisualCandidate(id=stable_id(source_hash,page,'unclassified-region',repr(box)),category='path',page=page,
            bounds=box,state='UNRESOLVED',method='recognition: retained unclassified geometry; not a component or conductor',
            evidence={'region_class':'UNKNOWN','suppressed':True,'noncomponent_geometry':True},
            unresolved=['Inspect suppressed geometry or create an explicit component/trace if appropriate']))
    for body in geometry_text_conflicts:
        output.append(VisualCandidate(id=stable_id(source_hash,page,'text-geometry-conflict',repr(body['bounds'])),category='path',page=page,
            bounds=body['bounds'],state='UNRESOLVED',method='recognition: geometry overlaps semantic text; retained separately',
            evidence={'region_class':'TEXT/GEOMETRY CONFLICT','suppressed':True,'noncomponent_geometry':True,'geometry':body},
            unresolved=['Inspect conflicting text and geometry; no pixels removed']))
    for ti,t in enumerate(texts[:3000]):
        options=[{'component':c.id,**option} for c,_,_,_ in components for option in c.evidence.get('value_assignments',[]) if option['token']==ti]
        output.append(VisualCandidate(id=stable_id(source_hash,page,'text',str(ti)+':'+t['text']),category='text',page=page,
            bounds=token_box(t),text=t['text'],method='recognition: '+t.get('method','source text'),
            evidence={'original_text':t['text'],'source_position':t['position'],'rotation':t.get('rotation',0),
                      'owner':claims.get(ti),'ownership_role':'value' if ti in value_owners else 'reference' if any(i==ti for i,_,_ in refs) else 'terminal' if ti in claims else None,'token':ti,'ownership_candidates':options}))
    return output, {'geometry':geometry_stats,'text_words':texts,'component_proposals':sum(c.category=='component' for c in output),
                    'owned_components':len(components),'suppressed_geometry':sum(c.evidence.get('suppressed',False) for c in output),
                    'ownership':[{'token':ti,'component':key} for ti,key in claims.items()],
                    'automatic_confirmations':0,'connection_proposals':0,'region':region}
