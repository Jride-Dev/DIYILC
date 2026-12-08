"""Transactional review operations over existing VisualCandidate paths; no electrical engine."""
from .visual_review import VisualCandidate
from .recognition import stable_id

def is_net(candidate):return candidate.category=='text' and candidate.evidence.get('record_type')=='net_group'

def net_groups(candidates,source_hash,page):
 from .schematic_import import Union
 union=Union();paths=[c for c in candidates if c.category=='path' and c.state!='REJECTED'];groups={}
 for c in paths:
  key=('path',c.id);union.find(key)
  for endpoint in [*c.endpoints,*c.evidence.get('attached_terminals',[])]:union.join(key,('terminal',*endpoint))
  if c.net_name and len(c.endpoints)==2:union.join(key,('label',c.evidence.get('label_scope','page:'+str(c.page)),c.domain,c.net_name))
 for c in paths:groups.setdefault(union.find(('path',c.id)),[]).append(c)
 result=[]
 for members in groups.values():
  ids=sorted(c.id for c in members);labels=sorted({c.net_name for c in members if c.net_name});domains={c.domain for c in members if c.net_name};points=[p for c in members for p in c.points];x=min((p[0] for p in points),default=0);y=min((p[1] for p in points),default=0);right=max((p[0] for p in points),default=x+1);bottom=max((p[1] for p in points),default=y+1)
  electrical=[c for c in members if len(c.endpoints)==2];review_members=electrical or members
  unresolved=sorted({s for c in review_members for s in c.unresolved})
  if len(domains)>1:unresolved.append('Conflicting named electrical domains')
  key=stable_id(source_hash,page,'net-group',':'.join(ids));result.append(VisualCandidate(id=key,category='text',page=page,bounds=(x,y,right-x,bottom-y),net_name=' / '.join(labels),text='Net proposal: '+str(len({tuple(e) for c in members for e in [*c.endpoints,*c.evidence.get('attached_terminals',[])]}))+' source terminals',domain=next(iter(domains)) if len(domains)==1 else 'signal',state='UNRESOLVED' if unresolved else 'PROPOSED',method='recognition: complete provisional net group',unresolved=unresolved,evidence={'record_type':'net_group','members':[c.id for c in review_members],'visual_members':ids,'terminals':[list(e) for e in sorted({tuple(e) for c in members for e in [*c.endpoints,*c.evidence.get('attached_terminals',[])]})],'source_segments':[segment for c in members for segment in c.evidence.get('source_segments',[c.points])],'labels':[e for c in members for e in c.evidence.get('labels',[])],'scope':'page:'+str(page),'requires_user_acceptance':True}))
 return [VisualCandidate.model_validate(c.model_dump(mode='json')) for c in result]

def review_net(session,key,decision):
 trial=session.model_copy(deep=True);group=trial.candidates[key]
 if not is_net(group):raise ValueError('Select a complete net proposal')
 members=group.evidence['members']
 if any(m not in trial.candidates for m in members):raise ValueError('Net has missing paths; run auto-trace again')
 if decision=='CONFIRMED':
  if group.unresolved:raise ValueError('; '.join(group.unresolved))
  if not any(len(trial.candidates[m].endpoints)==2 for m in members):
   terminals=group.evidence.get('terminals',[])
   if members or len(terminals)!=1:raise ValueError('Attach source terminals before confirming this network')
   cid,pin=terminals[0];component=trial.confirmed_components().get(cid)
   if not component or pin not in component.pins:raise ValueError('Confirm the source terminal before accepting a singleton label')
  else:trial.confirm_many(members)
 elif decision=='REJECTED':
  if any(trial.candidates[m].state=='CONFIRMED' for m in members):raise ValueError('Split/edit an existing confirmed net explicitly before rejection')
  for m in members:trial.candidates[m].state='REJECTED';trial.candidates[m].corrections.append('User rejected complete net')
 else:raise ValueError('Choose CONFIRMED or REJECTED')
 group=trial.candidates[key];group.state=decision
 if decision=='CONFIRMED':trial.confirm_many([])
 group=trial.candidates[key];group.corrections.append('User reviewed entire net: '+decision);trial.audit.append('Net '+key+' '+decision);session.candidates=trial.candidates;session.audit=trial.audit

def split_net(session,key,path_ids):
 trial=session.model_copy(deep=True);group=trial.candidates[key]
 if not is_net(group):raise ValueError('Select a net group')
 chosen=set(path_ids)
 if not chosen or not chosen<=set(group.evidence['members']):raise ValueError('Choose existing path IDs to disconnect')
 for pid in chosen:
  c=trial.candidates[pid];c.state='REJECTED';c.corrections.append('User explicitly split this connection from net')
  # Same-name labels must not silently rejoin a deliberately split partition.
 for pid in group.evidence['members']:
  trial.candidates[pid].evidence['label_scope']='split:'+key+':'+pid
 group.state='REJECTED';group.corrections.append('User split net');trial.audit.append('Split net '+key+' paths '+','.join(sorted(chosen)))
 fresh=net_groups([c for c in trial.candidates.values() if not is_net(c) and c.page==group.page],'review:'+key,group.page)
 for c in fresh:trial.candidates[c.id]=c
 session.candidates=trial.candidates;session.audit=trial.audit

def merge_nets(session,keys,endpoints):
 trial=session.model_copy(deep=True);groups=[trial.candidates[k] for k in keys]
 if len(groups)<2 or not all(is_net(c) for c in groups):raise ValueError('Select at least two net groups')
 if len({c.domain for c in groups})!=1:raise ValueError('Different electrical domains cannot be bulk merged')
 if len(endpoints)!=2:raise ValueError('Choose two explicit source terminals to join')
 from uuid import uuid4
 a,b=endpoints
 for endpoint,group in zip(endpoints,groups):
  if list(endpoint) not in group.evidence['terminals']:raise ValueError('Selected terminal does not belong to its net')
 comps=trial.confirmed_components()
 if any(cid not in comps or pin not in comps[cid].pins for cid,pin in endpoints):raise ValueError('Merge endpoints must be confirmed source terminals')
 p=[comps[cid].pins[pin] for cid,pin in endpoints]
 geometry=[seg for g in groups for seg in g.evidence.get('source_segments',[])]
 if len(groups)==2 and all(g.evidence.get('source_segments') for g in groups):
  left=[p for seg in groups[0].evidence['source_segments'] for p in (seg[0],seg[-1])];right=[p for seg in groups[1].evidence['source_segments'] for p in (seg[0],seg[-1])]
  import math
  bridge=min(((a,b) for a in left for b in right),key=lambda pair:math.dist(*pair));geometry.append(list(bridge))
 connection=VisualCandidate(id=str(uuid4()),category='path',page=groups[0].page,points=p,endpoints=endpoints,domain=groups[0].domain,method='manual explicit merge proposal',evidence={'requires_user_acceptance':True,'source_segments':geometry,'explicit_manual_bridge':True,'cross_page_relationship_reviewed':len({c.page for c in groups})>1,'label_scope':'reviewed-merge:'+':'.join(keys)})
 connection=VisualCandidate.model_validate(connection.model_dump(mode='json'));trial.candidates[connection.id]=connection
 # Merge proposes a bridge. Confirmation remains a separate explicit action.
 members=[m for g in groups for m in g.evidence['members'] if len(trial.candidates[m].endpoints)==2]+[connection.id]
 group=VisualCandidate(category='text',page=groups[0].page,method='manual explicit net merge',text='Reviewed merge proposal',domain=groups[0].domain,evidence={'record_type':'net_group','members':members,'terminals':[e for g in groups for e in g.evidence['terminals']],'source_segments':[seg for g in groups if g.page==groups[0].page for seg in g.evidence.get('source_segments',[])]+([p] if len({g.page for g in groups})==1 else []),'source_segments_by_page':{str(page):[seg for g in groups if g.page==page for seg in g.evidence.get('source_segments',[])] for page in {g.page for g in groups}},'requires_user_acceptance':True})
 for g in groups:g.state='REJECTED';g.corrections.append('Replaced by explicit merge proposal')
 group=VisualCandidate.model_validate(group.model_dump(mode='json'));trial.candidates[group.id]=group;trial.audit.append('Proposed merge '+group.id);session.candidates=trial.candidates;session.audit=trial.audit;return group.id
