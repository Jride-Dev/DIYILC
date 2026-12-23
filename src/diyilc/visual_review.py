"""Portable visual evidence and explicit human decisions. No inferred conductive proximity."""
from uuid import uuid4
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator

class VisualRecord(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class VisualCandidate(VisualRecord):
    id:str=Field(default_factory=lambda:str(uuid4()))
    category:Literal['component','path','text','junction','crossing','no_connect']='component'
    page:int=Field(default=0,ge=0,le=19)
    bounds:tuple[float,float,float,float]=(0,0,1,1)
    points:list[tuple[float,float]]=Field(default_factory=list,max_length=2000)
    state:Literal['CONFIRMED','PROPOSED','UNRESOLVED','REJECTED']='PROPOSED'
    method:str='manual'
    confidence:float|None=Field(default=None,ge=0,le=1)
    text:str=''
    reference:str=''
    kind:str='unknown'
    value:str=''
    pins:dict[str,tuple[float,float]]=Field(default_factory=dict)
    functions:dict[str,str]=Field(default_factory=dict)
    endpoints:list[tuple[str,str]]=Field(default_factory=list,max_length=2)
    routes:list[str]=Field(default_factory=list,max_length=100)
    net_name:str=''
    domain:Literal['signal','signal_ground','chassis_ground','protective_earth','reference','power']='signal'
    decision:Literal['connected','unconnected','unknown','covered']='unknown'
    unresolved:list[str]=Field(default_factory=list)
    corrections:list[str]=Field(default_factory=list)
    rotation:float=0
    package_choice:str=''
    pin_map:dict[str,str]=Field(default_factory=dict)
    evidence:dict=Field(default_factory=dict)

class VisualSession(VisualRecord):
    version:Literal[1]=1
    pages:dict[int,dict]=Field(default_factory=dict)
    selected_pages:list[int]=Field(default_factory=lambda:[0],max_length=20)
    candidates:dict[str,VisualCandidate]=Field(default_factory=dict,max_length=10000)
    display:dict[int,dict]=Field(default_factory=dict)
    provisional:bool=False
    audit:list[str]=Field(default_factory=list)

    @model_validator(mode='after')
    def consistent_ids(self):
        if any(key!=c.id for key,c in self.candidates.items()):raise ValueError('Visual candidate ID mismatch')
        return self

    def confirmed_components(self,selected_only=False):return {c.id:c for c in self.candidates.values() if c.category=='component' and c.state=='CONFIRMED' and (not selected_only or c.page in self.selected_pages)}

    def confirm(self,key):
        c=self.candidates[key]
        if c.category=='component':
            if not c.reference or '?' in c.reference:raise ValueError('Enter an explicit component reference')
            if any(v.id!=key and v.reference==c.reference and v.state=='CONFIRMED' and v.category=='component' for v in self.candidates.values()):raise ValueError('Duplicate reference '+c.reference)
            if not c.functions or set(c.pins)!=set(c.functions):raise ValueError('Assign every explicit source terminal position and function')
        elif c.category=='path':
            if len(c.endpoints)!=2:raise ValueError('Trace two explicit terminal markers before confirming a conductor')
            for ref,pin in c.endpoints:
                component=self.confirmed_components().get(ref)
                if not component or pin not in component.pins:raise ValueError('Route terminal must belong to a confirmed component')
            if any(n.category=='no_connect' and n.state=='CONFIRMED' and any(e in c.endpoints for e in n.endpoints) for n in self.candidates.values()):raise ValueError('Explicit no-connect conflicts with this conductor; review one decision first')
        elif c.category in ('junction','crossing'):
            if c.decision in ('unknown','covered'):raise ValueError('Choose connected or unconnected explicitly')
            if len(c.routes)<2 and not (c.decision=='unconnected' and c.evidence.get('incident_source_segments')):raise ValueError('Select at least two explicit route IDs')
            for route in c.routes:
                path=self.candidates.get(route)
                if not path or path.category!='path' or c.decision=='connected' and path.state!='CONFIRMED':raise ValueError('Connected junction routes must be confirmed conductors')
            if c.decision=='connected':
                from .schematic_import import point_on_segment
                if not c.points or any(not any(point_on_segment(c.points[0],a,b) for a,b in zip(self.candidates[r].points,self.candidates[r].points[1:])) for r in c.routes):raise ValueError('Connected junction must lie on all selected routes; gaps require an explicit traced bridge')
        elif c.category=='no_connect':
            if len(c.endpoints)!=1:raise ValueError('Choose one explicit terminal for no-connect')
            if any(n.category=='path' and n.state=='CONFIRMED' and c.endpoints[0] in n.endpoints for n in self.candidates.values()):raise ValueError('No-connect conflicts with a confirmed conductor; reject/remove the conductor first')
        c.state='CONFIRMED';c.corrections.append('User explicitly confirmed '+c.category);self.audit.append('Confirmed '+key)

    def confirm_many(self,keys):
        # Atomic: validation occurs on a private copy, so a conflict never leaves
        # an invisible partially accepted batch behind.
        trial=self.model_copy(deep=True)
        order={'component':0,'path':1,'no_connect':2,'junction':3,'crossing':3,'text':4}
        for key in sorted(set(keys),key=lambda k:order[trial.candidates[k].category]):
            candidate=trial.candidates[key]
            if candidate.state=='REJECTED':raise ValueError('Rejected proposals require explicit correction first')
            if candidate.method.startswith('recognition:') and candidate.unresolved:
                raise ValueError((candidate.reference or candidate.category)+': '+ '; '.join(candidate.unresolved))
            trial.confirm(key)
        from .schematic_import import Union
        union=Union();paths=[c for c in trial.candidates.values() if c.category=='path' and c.state=='CONFIRMED']
        for c in paths:union.join(tuple(c.endpoints[0]),tuple(c.endpoints[1]))
        singleton_labels=[c for c in trial.candidates.values() if c.state=='CONFIRMED' and c.evidence.get('record_type')=='net_group' and not c.evidence.get('members') and len(c.evidence.get('terminals',[]))==1 and c.net_name]
        for c in [*paths,*singleton_labels]:
            if c.net_name:
                endpoint=c.endpoints[0] if c.category=='path' else c.evidence['terminals'][0]
                union.join(tuple(endpoint),('label',c.domain,c.net_name,c.evidence.get('label_scope',c.evidence.get('scope','legacy-reviewed-global'))))
        for junction in trial.candidates.values():
            if junction.state=='CONFIRMED' and junction.category in ('junction','crossing') and junction.decision=='connected':
                ends=[tuple(trial.candidates[r].endpoints[0]) for r in junction.routes]
                for endpoint in ends[1:]:union.join(ends[0],endpoint)
        domains={}
        for c in [*paths,*singleton_labels]:
            if c.net_name:
                endpoint=c.endpoints[0] if c.category=='path' else c.evidence['terminals'][0]
                semantics=c.evidence.get('label_semantics',c.domain)
                if c.domain=='power':semantics='power:'+c.net_name
                domains.setdefault(union.find(tuple(endpoint)),set()).add(semantics)
        if any(len(values)>1 for values in domains.values()):raise ValueError('Bulk confirmation would join conflicting electrical domains; review the individual connections')
        memberships={}
        for component in trial.confirmed_components().values():
            for pin in component.pins:
                endpoint=(component.id,pin);memberships.setdefault(union.find(endpoint),set()).add(endpoint)
        for candidate in trial.candidates.values():
            if candidate.category=='no_connect' and candidate.state=='CONFIRMED':
                if any(len(memberships.get(union.find(tuple(endpoint)),set()))>1 for endpoint in candidate.endpoints):raise ValueError('Named net conflicts with an explicit no-connect; review one decision first')
        self.candidates=trial.candidates;self.audit=trial.audit

    def merge_recognition(self,incoming,page,region=None):
        def within(c):
            if not region:return True
            x,y,w,h=region;cx,cy,cw,ch=c.bounds
            if c.points:
                xs,ys=zip(*c.points)
                return min(xs)<=x+w and max(xs)>=x and min(ys)<=y+h and max(ys)>=y
            return x<=cx+cw/2<=x+w and y<=cy+ch/2<=y+h
        protected={k:c for k,c in self.candidates.items() if c.page!=page or not within(c) or c.method.startswith('manual') or c.state in ('CONFIRMED','REJECTED') or c.corrections}
        for c in incoming:
            if c.id not in protected and len(protected)<10000:protected[c.id]=c
        self.candidates=protected

    def needs_review(self,c):
        return (c.page in self.selected_pages and c.state in ('PROPOSED','UNRESOLVED')
                and c.category!='text' and not c.evidence.get('noncomponent_geometry'))

    def unresolved_count(self):return sum(map(self.needs_review,self.candidates.values()))

def reconstruct(source,session):
    session=session.model_copy(deep=True)
    from .schematic_ir import SchematicIR,SourceComponent,SourcePin,SourceNet,PinReference
    from .schematic_values import extract_value
    from .schematic_import import Union,finalize
    ir=SchematicIR(source=source,visual_review=session.model_copy(deep=True))
    if session.unresolved_count() and not session.provisional:raise ValueError('Review or reject unresolved candidates, or explicitly allow a provisional layout')
    confirmed=session.confirmed_components(selected_only=True);union=Union();terminals={}
    for key,c in confirmed.items():
        value,unit=extract_value(c.value,c.kind)
        ir.components[c.reference]=SourceComponent(reference=c.reference,symbol='visual:'+c.kind,kind=c.kind,value_text=c.value,normalized_value=value,normalized_unit=unit,
            pins={p:SourcePin(number=p,function=c.functions[p]) for p in c.pins},position=(c.bounds[0],c.bounds[1]),package_choice=c.package_choice,pin_map=c.pin_map,
            properties={'visual_candidate':key,'source_page':str(c.page+1),'review_status':'SOURCE-REVIEWED; not independently verified'})
        for pin in c.pins:terminals[(key,pin)]=(c.reference,pin);union.find((key,pin))
    if not confirmed:raise ValueError('Confirm at least one electrical component')
    paths={c.id:c for c in session.candidates.values() if c.page in session.selected_pages and c.category=='path' and c.state=='CONFIRMED'}
    for c in paths.values():
        if len(c.endpoints)!=2 or any(tuple(e) not in terminals for e in c.endpoints):raise ValueError('Confirmed route has missing/changed terminals; review it again')
        union.join(tuple(c.endpoints[0]),tuple(c.endpoints[1]))
    for c in session.candidates.values():
        if c.page in session.selected_pages and c.category in ('junction','crossing') and c.state=='CONFIRMED' and c.decision=='connected':
            if any(r not in paths for r in c.routes):raise ValueError('Connected junction references a route outside selected pages')
            session.confirm(c.id)
            endpoints=[tuple(paths[r].endpoints[0]) for r in c.routes]
            for endpoint in endpoints[1:]:union.join(endpoints[0],endpoint)
    # Labels are explicit user assignments, scoped to their reviewed electrical domain.
    labels={}
    for c in paths.values():
        if c.net_name:
            key=(c.domain,c.net_name,c.evidence.get('label_scope','legacy-reviewed-global'));endpoint=tuple(c.endpoints[0])
            if key in labels:union.join(labels[key],endpoint)
            labels[key]=endpoint
    single_labels={}
    for c in session.candidates.values():
        if c.state!='CONFIRMED' or c.page not in session.selected_pages or c.evidence.get('record_type')!='net_group' or c.evidence.get('members') or not c.net_name:continue
        values=c.evidence.get('terminals',[])
        if len(values)!=1 or tuple(values[0]) not in terminals:raise ValueError('Reviewed singleton label has a missing source terminal')
        endpoint=tuple(values[0]);scope=c.evidence.get('scope','page:'+str(c.page));key=(c.domain,c.net_name,scope)
        if key in labels:union.join(labels[key],endpoint)
        labels[key]=endpoint;single_labels[endpoint]=(c.domain,c.net_name)
    groups={}
    for endpoint,ref in terminals.items():groups.setdefault(union.find(endpoint),[]).append(PinReference(reference=ref[0],pin=ref[1]))
    for index,(root,pins) in enumerate(groups.items()):
        names={(c.domain,c.net_name) for c in paths.values() if c.net_name and union.find(tuple(c.endpoints[0]))==root}
        names|={value for endpoint,value in single_labels.items() if union.find(endpoint)==root}
        if len({d for d,n in names})>1:ir.issues.append('Explicit conductor joins different reviewed ground/power domains')
        domain=next(iter(names))[0] if len(names)==1 else 'signal';name=' / '.join(sorted(n for d,n in names)) or 'Reviewed net '+str(index+1)
        ir.nets.append(SourceNet(id='visual-net-'+str(index+1),name=name,domain=domain,pins=pins))
    for c in session.candidates.values():
        if c.page in session.selected_pages and c.category=='no_connect' and c.state=='CONFIRMED':
            if not c.endpoints or tuple(c.endpoints[0]) not in terminals:raise ValueError('No-connect references a missing terminal')
            ref,pin=terminals[tuple(c.endpoints[0])];ir.components[ref].pins[pin].no_connect=True
            if any(c.endpoints[0] in p.endpoints for p in paths.values()):raise ValueError('Confirmed no-connect conflicts with a confirmed conductor')
    ir.review_notes.append('SOURCE-REVIEWED CONNECTIVITY. Layout comparison is consistency checking, not independent proof of visual-source correctness.')
    session.provisional=bool(session.unresolved_count())
    if session.provisional:ir.issues.append('PROVISIONAL visual reconstruction: unresolved regions/connections remain ('+str(session.unresolved_count())+')')
    ir.visual_review=session
    return finalize(ir)
