"""Scale-aware pixel paths and source attachments; outputs review proposals only.
The existing VisualSession/SchematicIR/electrical graph remains authoritative.
"""
import base64,math,re,time
from collections import defaultdict,deque
from .recognition import stable_id,bounds,center,inside,reference,PART
from .visual_review import VisualCandidate
from .schematic_symbols import net_domain

LABEL=re.compile(r'(?:[+-]\d+(?:\.\d+)?V|B\+|[A-Z][A-Z_]{1,24})$')
SEMANTICS={'GND':'signal_ground','AGND':'signal_ground','DGND':'signal_ground','PGND':'power_ground','CHASSIS':'chassis_ground','EARTH':'protective_earth','PE':'protective_earth','VREF':'reference_voltage','VBIAS':'virtual_ground','VGND':'virtual_ground','HT':'power','B+':'power','VCC':'power','VDD':'power','VSS':'power'}

def image_data(document):
 import cv2,numpy as np
 gray=cv2.imdecode(np.frombuffer(base64.b64decode(document['original_png']),np.uint8),cv2.IMREAD_GRAYSCALE)
 _,ink=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
 distance=cv2.distanceTransform(ink,cv2.DIST_L2,3)
 # Medial values on long, straight runs exclude broad filled symbols/text blobs.
 ridge=(distance>=cv2.dilate(distance,np.ones((3,3),np.uint8))-.01)&(distance>0)
 samples=distance[ridge];samples=samples[samples<=np.percentile(samples,70)] if len(samples) else []
 thickness=max(1.,float(np.median(samples))*2) if len(samples) else 1.
 lengths=[];span=max(7,round(thickness*6))
 for straight in (cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,span),np.uint8)),cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((span,1),np.uint8)).T):
  padded=np.pad((straight>0).astype(np.int8),((1,1),(0,0)));delta=np.diff(padded,axis=0)
  for col in range(delta.shape[1]):
   starts=np.flatnonzero(delta[:,col]==1);ends=np.flatnonzero(delta[:,col]==-1)
   lengths.extend((ends-starts).tolist())
 if lengths:thickness=max(1.,float(np.median(lengths)))
 return gray,ink,distance,thickness,document['width']/gray.shape[1],document['height']/gray.shape[0]

def thin(ink):
 """Bounded Zhang-Suen thinning. Source pixels are never modified."""
 import numpy as np
 a=(ink>0).astype(np.uint8);a[[0,-1],:]=0;a[:,[0,-1]]=0
 for _ in range(48):
  changed=False
  for phase in (0,1):
   p=a[1:-1,1:-1];n=[a[:-2,1:-1],a[:-2,2:],a[1:-1,2:],a[2:,2:],a[2:,1:-1],a[2:,:-2],a[1:-1,:-2],a[:-2,:-2]]
   count=sum(n);trans=sum((n[i]==0)&(n[(i+1)%8]>0) for i in range(8))
   first=n[0]*n[2]*(n[4] if phase==0 else n[6]);second=(n[2] if phase==0 else n[0])*n[4]*n[6]
   remove=(p>0)&(count>=2)&(count<=6)&(trans==1)&(first==0)&(second==0)
   if remove.any():p[remove]=0;changed=True
  if not changed:break
 return a

def pixel_paths(skeleton,limit=1200):
 import numpy as np
 pixels={tuple(p) for p in np.argwhere(skeleton>0)}
 if len(pixels)>120000:raise ValueError('Auto-trace exceeds 120000 skeleton pixels; crop the source')
 def neighbors(p):
  y,x=p;out=[]
  for dy,dx in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)):
   q=(y+dy,x+dx)
   if q not in pixels:continue
   if dx and dy and ((y+dy,x) in pixels or (y,x+dx) in pixels):continue
   out.append(q)
  return out
 adj={p:neighbors(p) for p in pixels};nodes={p for p,n in adj.items() if len(n)!=2};visited=set();paths=[]
 # Closed shapes without an endpoint are retained as uncertain symbol/outline evidence.
 for start in sorted(nodes):
  for nxt in adj[start]:
   edge=frozenset((start,nxt))
   if edge in visited:continue
   route=[start,nxt];visited.add(edge);prev,current=start,nxt
   while current not in nodes:
    options=[q for q in adj[current] if q!=prev]
    if not options:break
    q=options[0];visited.add(frozenset((current,q)));route.append(q);prev,current=current,q
   if len(route)>1:paths.append([(float(x),float(y)) for y,x in route])
   if len(paths)>=limit:return paths,adj
 return paths,adj

def local_text(document,components,texts,enabled):
 """Bounded symbol-neighborhood OCR, not whole-page upscaling or model downloads."""
 if not enabled or document['texts']:return texts
 import cv2
 from .recognition_ocr import offline_ocr
 gray,ink,dist,stroke,sx,sy=image_data(document);out=list(texts)
 for c in components[:12]:
  box=c.evidence.get('body_bounds',c.bounds);x,y,w,h=box;pad=max(w,h)*.9
  left=max(0,int((x-pad)/sx));right=min(gray.shape[1],int((x+w+pad)/sx));top=max(0,int((y-pad)/sy));bottom=min(gray.shape[0],int((y+h+pad)/sy))
  if right<=left or bottom<=top:continue
  crop=gray[top:bottom,left:right];payload=dict(document,width=(right-left)*sx,height=(bottom-top)*sy,original_png=base64.b64encode(cv2.imencode('.png',crop)[1]).decode())
  for word in offline_ocr(payload)['words']:
   word=dict(word);wx,wy=word['position'];word['position']=(wx+left*sx,wy+top*sy)
   if 'bounds' in word:
    bx,by,bw,bh=word['bounds'];word['bounds']=(bx+left*sx,by+top*sy,bw,bh)
   word['original']=word['text'];word['method']='local '+word['method']
   if not any(t['text']==word['text'] and math.dist(t['position'],word['position'])<max(3,stroke*4*sx) for t in out):out.append(word)
 return out[:3000]

def refine_terminals(document,components,texts):
 import cv2,numpy as np
 gray,ink,dist,stroke,sx,sy=image_data(document)
 lines=cv2.HoughLinesP(ink,1,np.pi/360,threshold=max(6,round(stroke*3)),minLineLength=max(5,round(stroke*4)),maxLineGap=0)
 lines=lines.reshape(-1,4)[:1600] if lines is not None else []
 for c in components:
  if c.state in ('CONFIRMED','REJECTED') or c.corrections:continue
  if c.evidence.get('recognition_evidence',{}).get('geometry') and c.pins:
   # A lead's far end may be another symbol or a branch. Keep body contacts.
   continue
  box=c.evidence.get('body_bounds',c.bounds);cx,cy=center(box);candidates=[]
  for x1,y1,x2,y2 in lines:
   a=(float(x1)*sx,float(y1)*sy);b=(float(x2)*sx,float(y2)*sy);length=math.dist(a,b)
   for near,far in ((a,b),(b,a)):
    if not inside(near,box,stroke*5*sx) or inside(far,box,stroke*sx):continue
    if length>max(box[2:])*.85:continue
    dx=far[0]-near[0];dy=far[1]-near[1]
    x,y,w,h=box
    horizontal=(far[0]<x or far[0]>x+w) and y<=near[1]<=y+h and abs(dx)>length*.94
    vertical=(far[1]<y or far[1]>y+h) and x<=near[0]<=x+w and abs(dy)>length*.94
    if not (horizontal or vertical):continue
    # Extend only over actual contiguous ink; this is not gap bridging.
    direction=(1 if dx>0 else -1,0) if horizontal else (0,1 if dy>0 else -1)
    fx,fy=round(far[0]/sx),round(far[1]/sy)
    for _ in range(round(max(w/sx,h/sy))):
     nx=fx+direction[0];ny=fy+direction[1]
     if not (0<=nx<ink.shape[1] and 0<=ny<ink.shape[0]) or not ink[ny,nx]:break
     fx,fy=nx,ny
    far=(fx*sx,fy*sy)
    if math.dist(far,(cx,cy))<math.dist(near,(cx,cy))+stroke*2*sx:continue
    if any(math.dist(far,p)<stroke*3*sx for p in candidates):continue
    candidates.append(far)
  if not 1<=len(candidates)<=16:continue
  if c.kind in ('resistor','capacitor','polarized_capacitor') and (c.pins or len(candidates)!=2):continue
  pins={};functions={};evidence=[];proposals=[]
  for i,p in enumerate(sorted(candidates)):
   labels=[]
   for t in texts:
    raw=t['text'].strip()
    if not re.fullmatch(r'\d{1,3}|tip|ring|sleeve|case|coil_[ab]_(?:start|finish)|shield|pole_[ab]_(?:common|throw_[123])',raw,re.I):continue
    tx,ty=t['position'];boxtext=t.get('bounds',(tx,ty-12*sx,10*sx,12*sy));height=boxtext[3]
    if not inside(t['position'],box,-stroke*sx) and math.dist((tx+height*.7,ty+height*.4),p)<max(stroke*8*sx,height*2.2):labels.append((math.dist((tx+height*.7,ty+height*.4),p),raw,t))
   labels.sort(key=lambda v:v[0]);key=labels[0][1] if labels else 'source_'+str(i+1)
   proposals.append((labels[0][0] if labels else 1000,key,p,labels))
  for cost,key,p,labels in sorted(proposals):
   if key in pins:continue
   pins[key]=p;functions[key]=c.functions.get(key,'unknown');evidence.append({'id':key,'position':p,'source_label':labels[0][2] if labels else None,'status':'PROPOSED','not_manufacturer_numbering':True})
  c.evidence.setdefault('machine_before_auto_trace',{'pins':c.pins,'kind':c.kind,'value':c.value,'functions':c.functions});c.pins=pins;c.functions=functions;c.evidence['terminal_proposals']=evidence
  c.evidence['line_thickness_source_units']=stroke*sx
 return components

def junction_features(ink,distance,point,stroke):
 import numpy as np
 x,y=map(round,point);h,w=ink.shape;radius=max(3,round(stroke*3));x0=max(0,x-radius);x1=min(w,x+radius+1);y0=max(0,y-radius);y1=min(h,y+radius+1)
 if not (0<=x<w and 0<=y<h):return {'classification':'UNRESOLVED'}
 peak=float(distance[max(0,y-1):min(h,y+2),max(0,x-1):min(w,x+2)].max())
 # A normal thick crossing has a core radius around 0.7*line width.
 dot=peak>=stroke*1.55
 return {'classification':'LIKELY CONNECTED' if dot else 'LIKELY UNCONNECTED','core_radius_pixels':peak,'line_thickness_pixels':stroke,'requires_user_acceptance':True}

def trace(document,components,texts,source_hash,ocr=True,refine=True,junction_reviews=()):
 import cv2,numpy as np
 from .schematic_import import Union
 started=time.monotonic();components=[c.model_copy(deep=True) for c in components if c.category=='component'];texts=local_text(document,components,texts,ocr) if refine else texts
 if refine and not document['shapes']:components=refine_terminals(document,components,texts)
 gray,ink,distance,stroke,sx,sy=image_data(document);mask=ink.copy();page=document['page'];output=[]
 # Mask recognized annotations and symbol bodies, preserving original pixels.
 from .trace_layers import cad_layer,lead_exit,anchored_labels,contact
 layer,anchors=cad_layer(document,components,texts,stroke,sx,sy)
 if layer is not None:
  mask=layer.copy();ink=layer;distance=cv2.distanceTransform(ink,cv2.DIST_L2,3)
 for t in texts if layer is None else ():
  x,y=t['position'];bx,by,bw,bh=t.get('bounds',(x,y-12*sy,max(8,len(t['text'])*6)*sx,14*sy))
  x0=max(0,int(bx/sx));y0=max(0,int(by/sy));x1=max(0,min(mask.shape[1],math.ceil((bx+bw)/sx)));y1=max(0,min(mask.shape[0],math.ceil((by+bh)/sy)));mask[y0:y1,x0:x1]=0
 for c in components:
  if layer is not None and c.kind in ('capacitor','polarized_capacitor'):
   x,y,w,h=c.bounds
   pad=stroke*(3.6 if c.kind=='polarized_capacitor' else 2)
   mask[max(0,int(y/sy-pad)):math.ceil((y+h)/sy+pad),max(0,int(x/sx-pad)):math.ceil((x+w)/sx+pad)]=0
   continue
  x,y,w,h=c.evidence.get('body_bounds',c.bounds);pad=stroke*.75;x0=max(0,int(x/sx-pad));y0=max(0,int(y/sy-pad));x1=max(0,min(mask.shape[1],math.ceil((x+w)/sx+pad)));y1=max(0,min(mask.shape[0],math.ceil((y+h)/sy+pad)));mask[y0:y1,x0:x1]=0
 routes,adj=pixel_paths(thin(mask));pin_pixels=[(p[0]/sx,p[1]/sy) for c in components for p in c.pins.values()]
 routes=[r for r in routes if sum(math.dist(a,b) for a,b in zip(r,r[1:]))>=stroke*5 or any(math.dist(q,p)<=stroke*3 for q in (r[0],r[-1]) for p in pin_pixels)]
 route_nodes=defaultdict(list)
 for i,r in enumerate(routes):
  for p in (tuple(r[0]),tuple(r[-1])):route_nodes[p].append(i)
 union=Union();junctions=[];ambiguous_routes=set()
 for i in range(len(routes)):union.find(i)
 for point,indices in route_nodes.items():
  unique=sorted(set(indices))
  if len(unique)<2:continue
  features=junction_features(ink,distance,point,stroke)
  reviewed=next((c for c in junction_reviews if c.state=='CONFIRMED' and c.points and math.dist((point[0]*sx,point[1]*sy),c.points[0])<=stroke*3*sx),None)
  if reviewed:features.update(classification='LIKELY CONNECTED' if reviewed.decision=='connected' else 'LIKELY UNCONNECTED',user_reviewed_junction=reviewed.id)
  if (not reviewed or reviewed.decision!='unconnected') and (len(unique)==2 or features['classification']=='LIKELY CONNECTED'):
   for i in unique[1:]:union.join(unique[0],i)
  elif len(unique)==4:
   directions={}
   for i in unique:
    r=routes[i];q=r[min(len(r)-1,max(1,round(stroke*4)))] if tuple(r[0])==point else r[max(0,len(r)-1-max(1,round(stroke*4)))];dx=q[0]-point[0];dy=q[1]-point[1];length=math.hypot(dx,dy)
    if length:directions[i]=(dx/length,dy/length)
   paired=set()
   for i in unique:
    if i in paired or i not in directions:continue
    options=[j for j in unique if j!=i and j not in paired and j in directions and sum(a*b for a,b in zip(directions[i],directions[j]))<-.95]
    if len(options)==1:union.join(i,options[0]);paired.update((i,options[0]))
   if not reviewed:ambiguous_routes.update(unique)
  if len(unique)>2:junctions.append((point,unique,features))
 groups=defaultdict(list)
 for i,r in enumerate(routes):groups[union.find(i)].append(i)
 attachments=defaultdict(list);attach_evidence=[]
 for c in components:
  for pin,p in c.pins.items():
   px,py=p[0]/sx,p[1]/sy;rank=[]
   if layer is not None and not c.corrections and c.state=='PROPOSED':
    px,py=lead_exit(c,p,sx,sy,stroke)
   for i,r in enumerate(routes):
    best=min((math.dist((px,py),q),q) for q in r)
    if layer is not None and not c.corrections and c.state=='PROPOSED':
     if not contact(c,(px,py),best[1],ink,sx,sy,stroke):continue
    elif best[0]>stroke*3:continue
    rank.append((best[0],i,best[1]))
   rank.sort()
   if rank:
    roots={union.find(i) for d,i,q in rank if d<=rank[0][0]+stroke*.5}
    if len(roots)==1:
     d,i,q=rank[0];key=union.find(i);attachments[key].append((c.id,pin,p));attach_evidence.append({'component':c.id,'pin':pin,'position':p,'source_anchor':(q[0]*sx,q[1]*sy),'distance_source_units':d*sx,'route':i,'state':'PROPOSED'})
 # Label proposals require a visible terminal/lead; signed supply values alone do not qualify.
 labels=defaultdict(list);label_evidence=[]
 # A repeated port legend is also useful on block diagrams without rails.
 # Require two distinct numbered contacts, visible ink and an aligned caption.
 ports=defaultdict(set)
 if not document['texts'] and layer is None:
  for t in texts:
   word=t['text'].strip()
   if word not in SEMANTICS and word not in ('INPUT','OUTPUT','BASE','COLLECTOR','EMITTER') and not re.fullmatch(r'[+-]\d+(?:\.\d+)?V',word):continue
   if not t.get('bounds') or t.get('method','').startswith('local '):continue
   x,y,w,h=t['bounds']
   owners=[]
   for part in components:
    for terminal,(u,v) in part.pins.items():
     if not terminal.isdigit() or not (x<=u<=x+w and 0<y-v<h*.65):continue
     i,j=round(u/sx),round(v/sy);radius=max(4,round(h/sy*.5))
     sample=ink[max(0,j-1):j+2,max(0,i-radius):i+radius+1]
     if sample.size and (sample>0).any(axis=0).sum()>=radius*.7:owners.append((part.id,terminal))
   if len(owners)==1:ports[word].add(owners[0])
 anchored=anchored_labels(anchors,routes,union,attachments,ambiguous_routes,stroke)
 for root,options in anchored.items():
  if len(options)!=1:continue
  label,proof=next(iter(options.items()))
  cid,pin,p=attachments[root][0];scope='page:'+str(page);domain=net_domain(label)
  labels[(scope,domain,label)].append((cid,pin,p))
  label_evidence.append(dict(component=cid,pin=pin,label=label,domain=domain,scope=scope,evidence=proof,ambiguous=False))
 for c in components:
  body=c.evidence.get('body_bounds',c.bounds)
  reviewed=c.evidence.get('reviewed_terminal_labels',{})
  for pin,p in c.pins.items():
   candidates=[]
   for t in texts:
    label=t['text'].strip();upper=label.upper();tx,ty=t['position'];bx,by,bw,bh=t.get('bounds',(tx,ty-12*sy,len(label)*6*sx,14*sy))
    if not LABEL.fullmatch(label) or reference(label) or PART.fullmatch(label) or upper in ('NPN','PNP','UNKNOWN','INPUTS','OUTPUTS'):continue
    if not document['texts']:
     if (c.id,pin) not in ports[label] or len({key for key,_ in ports[label]})<2:continue
     if not (bx<=p[0]<=bx+bw and 0<by-p[1]<bh*.65) or t.get('method','').startswith('local '):continue
    if inside((bx,by+bh/2),body,-stroke*sx):continue
    if body[0]<=bx<=body[0]+body[2] and by+bh<body[1]:continue
    dx=max(bx-p[0],p[0]-(bx+bw),0);dy=max(by-p[1],p[1]-(by+bh),0);cost=math.hypot(dx,dy)
    if cost<=max(stroke*5*sx,bh*2.7):candidates.append((cost,label,t))
   candidates.sort(key=lambda a:a[0])
   visible=any(e['component']==c.id and e['pin']==pin for e in attach_evidence)
   px,py=round(p[0]/sx),round(p[1]/sy)
   if not visible and c.evidence.get('terminal_proposals'):
    visible=bool(ink[max(0,py-1):py+2,max(0,px-1):px+2].any())
   if pin in reviewed:
    value=reviewed[pin];label=value if isinstance(value,str) else value.get('name','');evidence={'method':'explicit user-reviewed source terminal label','source_position':p};ambiguous=False
   elif candidates and visible and layer is None:
    _,label,evidence=candidates[0];ambiguous=len(candidates)>1 and candidates[1][0]-candidates[0][0]<stroke*2*sx and candidates[1][1]!=label
   else:continue
   if not label:continue
   domain=net_domain(label);scope='page:'+str(page);labels[(scope,domain,label)].append((c.id,pin,p));label_evidence.append({'component':c.id,'pin':pin,'label':label,'domain':domain,'scope':scope,'evidence':evidence,'ambiguous':ambiguous})
 for key,indices in groups.items():
  geometry=[]
  for i in indices:
   r=routes[i];poly=cv2.approxPolyDP(np.array(r,np.float32).reshape(-1,1,2),max(.3,stroke*.2),False).reshape(-1,2);geometry.append([(float(x)*sx,float(y)*sy) for x,y in poly])
  members=attachments.get(key,[]);memberids=[]
  for first,second in zip(members,members[1:]):
   # Preserve every segment in the provisional net, not a straight endpoint chord.
   cid=stable_id(source_hash,page,'trace-conductor',repr((first[:2],second[:2],geometry)))
   path=VisualCandidate(id=cid,category='path',page=page,points=geometry[0],endpoints=[first[:2],second[:2]],unresolved=['Review straight-through continuity at an unresolved crossing'] if any(i in ambiguous_routes for i in indices) else [],method='recognition: auto-trace observed conductor network',evidence={'source_segments':geometry,'attachments':[e for e in attach_evidence if union.find(e['route'])==key],'label_scope':'page:'+str(page),'requires_user_acceptance':True})
   if key in anchored:
    if len(anchored[key])==1:
     path.net_name=next(iter(anchored[key]));path.domain=net_domain(path.net_name)
     path.evidence['label_semantics']=SEMANTICS.get(path.net_name,path.domain)
     path.evidence['labels']=list(anchored[key].values())
    else:path.unresolved.append('Different rail labels appear on the same trace')
   output.append(path);memberids.append(cid)
  if not memberids:
   cid=stable_id(source_hash,page,'trace-fragment',repr(geometry));output.append(VisualCandidate(id=cid,category='path',page=page,points=geometry[0],state='UNRESOLVED',method='recognition: observed line network; electrical role unresolved',unresolved=['Review conductor versus annotation/symbol and attach source terminals'],evidence={'source_segments':geometry,'fragment':True,'attached_terminals':[list(m[:2]) for m in members],'requires_user_acceptance':True}));memberids=[cid]
 for (scope,domain,label),members in labels.items():
  for first,second in zip(members,members[1:]):
   cid=stable_id(source_hash,page,'trace-label',repr((scope,label,first[:2],second[:2])));proof=[e for e in label_evidence if (e['component'],e['pin']) in (first[:2],second[:2])]
   output.append(VisualCandidate(id=cid,category='path',page=page,points=[first[2],second[2]],endpoints=[first[:2],second[:2]],net_name=label,domain=domain,method='recognition: auto-trace named-net references; no drawn chord',unresolved=['Review competing label ownership'] if any(e['ambiguous'] for e in proof) else [],evidence={'labels':proof,'label_semantics':SEMANTICS.get(label,domain),'label_scope':scope,'source_segments':[],'no_drawn_chord':True,'requires_user_acceptance':True}))
 for point,indices,features in junctions:
  p=(point[0]*sx,point[1]*sy);output.append(VisualCandidate(id=stable_id(source_hash,page,'trace-junction',repr(p)),category='junction',page=page,points=[p],state='UNRESOLVED',decision='unknown',method='recognition: scale-aware raster branch/crossing',unresolved=['Review crossing and select conductor routes before confirmation'],evidence={**features,'incident_source_segments':[[(x*sx,y*sy) for x,y in routes[i]] for i in indices]}))
 # Small, aligned interruptions are explicit bridge suggestions, never graph unions.
 ends=[(i,side,r[side]) for i,r in enumerate(routes) for side in (0,-1)]
 for n,(i,side,a) in enumerate(ends[:500]):
  if len(route_nodes[tuple(a)])!=1:continue
  inward=routes[i][1 if side==0 else -2];vx=a[0]-inward[0];vy=a[1]-inward[1];norm=math.hypot(vx,vy)
  for j,other,b in ends[n+1:500]:
   gap=math.dist(a,b)
   if i==j or not stroke*1.5<gap<stroke*8 or len(route_nodes[tuple(b)])!=1:continue
   other_inside=routes[j][1 if other==0 else -2];ox=b[0]-other_inside[0];oy=b[1]-other_inside[1];other_norm=math.hypot(ox,oy)
   midpoint=((a[0]+b[0])*sx/2,(a[1]+b[1])*sy/2)
   if any(inside(midpoint,c.evidence.get('body_bounds',c.bounds),stroke*sx) for c in components):continue
   if norm and other_norm and ((b[0]-a[0])*vx+(b[1]-a[1])*vy)/(gap*norm)>.96 and ((a[0]-b[0])*ox+(a[1]-b[1])*oy)/(gap*other_norm)>.96:
    p=[(a[0]*sx,a[1]*sy),(b[0]*sx,b[1]*sy)];output.append(VisualCandidate(id=stable_id(source_hash,page,'trace-gap',repr(p)),category='path',page=page,points=p,state='UNRESOLVED',method='recognition: possible broken-conductor bridge; not connected',unresolved=['Explicitly review interrupted conductor and terminal endpoints'],evidence={'bridge':True,'classification':'UNRESOLVED','gap_source_units':gap*sx,'requires_user_acceptance':True}))
    if sum(c.evidence.get('bridge',False) for c in output)>=100:break
 from .net_review import net_groups
 for e in attach_evidence:
  key=stable_id(source_hash,page,'trace-attachment',repr((e['component'],e['pin'],e['source_anchor'])))
  output.append(VisualCandidate(id=key,category='text',page=page,points=[tuple(e['source_anchor'])],text='Terminal attachment '+e['pin'],method='recognition: proposed source terminal attachment',evidence={**e,'record_type':'terminal_attachment','requires_user_acceptance':True}))
 result=[*components,*output];result.extend(net_groups(result,source_hash,page))
 for (scope,domain,label),members in labels.items():
  if len(members)!=1:continue
  if any(c.category=='path' and c.net_name==label and members[0][:2] in c.endpoints for c in output):continue
  cid,pin,p=members[0];key=stable_id(source_hash,page,'trace-singleton',repr((scope,label,cid,pin)))
  result.append(VisualCandidate(id=key,category='text',page=page,bounds=(p[0]-5,p[1]-5,10,10),text='Single-terminal net reference',net_name=label,domain=domain,method='recognition: explicit singleton net label',evidence={'record_type':'net_group','members':[],'terminals':[[cid,pin]],'source_segments':[],'scope':scope,'label_semantics':SEMANTICS.get(label,domain),'requires_user_acceptance':True}))
 return result,{'elapsed_seconds':round(time.monotonic()-started,3),'line_thickness_pixels':stroke,'pixel_to_source':[sx,sy],'original_pixels_preserved':True,'observed_segments':len(routes),'terminal_attachments':attach_evidence,'label_assignments':label_evidence,'junctions':len(junctions),'candidate_paths':sum(c.category=='path' for c in output),'automatic_confirmations':0,'text_words':texts}
