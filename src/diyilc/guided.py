"""Group existing readiness items. Decisions never add a contact to the project."""
from collections import defaultdict
from dataclasses import dataclass
from math import dist
from . import board, readiness as rd
from .board_parts import SHAPES, options, mapping, VARIANTS
from .schematic_layout import compare_source

STAGES=("Check the schematic","Choose your components","Check board and wiring",
        "Review the build","Generate instructions")
NAMES={"axial":"Axial resistors","long":"Wide axial resistors","film":"Film capacitors",
       "ceramic":"Ceramic capacitors","electro":"Polarized capacitors","compact":"Compact capacitors",
       "dip":"Amplifier chips","socket":"Socketed chips","control":"Gain and tone controls",
       "header":"Two-pin connectors","post":"Wire posts","jack":"Audio jacks"}


@dataclass(frozen=True)
class Question:
    stage: int
    title: str
    keys: tuple
    action: str
    severity: str
    done: bool=False

    @property
    def token(self):
        return str(self.stage)+"/"+self.keys[0]


def labels(session,c):
    return [a for a in session.pages.get(c.page,{}).get("auto_trace",{}).get("label_assignments",[])
            if not a.get("ambiguous") and a.get("evidence",{}).get("symbol_bounds")]


def symbol_at(session,c):
    for label in labels(session,c):
        x,y,w,h=label["evidence"]["symbol_bounds"]
        if any(x<=i<=x+w and y<=j<=y+h for i,j in c.points):
            return label
    return None


def source_sets(v):
    if not v:return []
    marks=[c for c in v.candidates.values() if v.needs_review(c) or
           (c.page in v.selected_pages and c.evidence.get("guided_review"))]
    # Only group short unattached strokes that start at the same marked symbol tip.
    groups=defaultdict(list)
    for c in marks:
        hit=symbol_at(v,c)
        key=c.id
        if hit and c.points and hit["domain"]=="power":
            x,y,w,h=hit["evidence"]["symbol_bounds"]
            if ((c.category=="junction" and c.evidence.get("classification")=="LIKELY UNCONNECTED")
                or (c.category=="path" and c.evidence.get("fragment") and not c.evidence.get("attached_terminals")
                    and all(x<=i<=x+w and y<=j<=y+h for i,j in c.points))):
                key=(c.page,c.points[0],hit["component"],hit["pin"])
        groups[key].append(c)
    result=[]
    for group in groups.values():
        if len(group)>1 and sum(c.category=="junction" for c in group)==1:
            result.append(group)
        else:result.extend([c] for c in group)
    return result


def context(ir,c):
    """Find reviewed paths carrying this exact source vertex on this page."""
    v=ir.visual_review
    if not c.points:return [],[],[]
    # Index observations by exact source vertices only.
    candidates=[]
    for d in v.candidates.values():
        if d.category!="path" or d.page!=c.page or d.state!="CONFIRMED":continue
        segments=d.evidence.get("source_segments",[])
        if any(tuple(q)==c.points[0] for s in segments for q in s):candidates.append(d)
    contacts={tuple(t) for d in candidates for t in d.endpoints}
    contacts.update(tuple(t) for t in c.evidence.get("attached_terminals",[]))
    names={(v.candidates[k].reference,p) for k,p in contacts if k in v.candidates}
    nets=[n for n in ir.nets if any((t.reference,t.pin) in names for t in n.pins)]
    return candidates,sorted(names),nets


def covered_dot(ir,c):
    """A filled three-way dot must already be accounted for on every arm.

    Follow the recorded image polylines only to check branch coverage. This
    never unions terminals or invents a bridge across a gap.
    """
    ev=c.evidence
    inc=ev.get("incident_source_segments",[])
    width=ev.get("line_thickness_pixels",0)
    if (c.category!="junction" or len(c.points)!=1 or len(inc)!=3 or not width
        or ev.get("classification")!="LIKELY CONNECTED" or ev.get("core_radius_pixels",0)<1.75*width
        or ev.get("conflicts") or c.routes or c.decision!="unknown"):return None
    point=c.points[0]
    if any(other.id!=c.id and other.page==c.page and other.state!="REJECTED"
           and other.category in ("junction","crossing","path") and other.state!="CONFIRMED"
           and point in other.points for other in ir.visual_review.candidates.values()):return None
    directions=set()
    ends=set()
    for seg in inc:
        if len(seg)<2:return None
        if tuple(seg[-1])==point:seg=seg[::-1]
        if tuple(seg[0])!=point:return None
        ends.add(tuple(seg[-1]))
        other=next((q for q in seg if dist(point,q)>=width*3),None)
        if other is None:return None
        dx,dy=other[0]-point[0],other[1]-point[1]
        if min(abs(dx),abs(dy))>.45*max(abs(dx),abs(dy)):return None
        directions.add(("x",dx>0) if abs(dx)>abs(dy) else ("y",dy>0))
    if len(directions)!=3 or len(ends)!=3:return None
    paths,names,nets=context(ir,c)
    if len(nets)!=1 or len(names)<3:return None
    if not set(names)<={(t.reference,t.pin) for t in nets[0].pins}:return None
    first=paths[0].evidence
    contacts={tuple(e) for d in paths for e in d.endpoints}
    anchors=first.get("attachments",[])
    if {(a["component"],a["pin"]) for a in anchors}!=contacts:return None
    for key,pin in contacts:
        part=ir.visual_review.candidates.get(key)
        if not part or part.state!="CONFIRMED" or pin not in part.pins or part.page!=c.page:return None
    if any(d.unresolved or d.evidence.get("conflicts") or
           d.evidence.get("source_segments")!=first["source_segments"] or
           d.evidence.get("attachments")!=anchors for d in paths):return None
    edges=defaultdict(set)
    for seg in first["source_segments"]:
        if len(seg)<2:return None
        a,b=tuple(seg[0]),tuple(seg[-1])
        edges[a].add(b)
        edges[b].add(a)
    if edges[point]!=ends:return None
    terminals={tuple(a["source_anchor"]) for a in anchors if a.get("source_anchor")}
    visited={point}
    for end in ends:
        todo=[(end,point)]
        found=False
        while todo:
            here,previous=todo.pop()
            if here in visited:return None
            visited.add(here)
            if here in terminals:found=True
            todo.extend((q,here) for q in edges[here] if q!=previous)
        if not found:return None
    return sorted(d.id for d in paths)


def support(p,c):
    ir=p.imported_schematic.ir
    paths,names,nets=context(ir,c)
    return rd.digest([ir.source.sha256,c.page,c.points,
        {k:v for k,v in c.evidence.items() if k!="guided_review"},
        sorted((d.id,d.endpoints,d.points,d.evidence.get("source_segments"),d.evidence.get("attachments")) for d in paths),
        names,sorted((n.name,n.domain,sorted((t.reference,t.pin) for t in n.pins)) for n in nets),
        p.assembly.board.reference.get("sha256") if c.evidence.get("guided_review",{}).get("automatic") else None])


def mark(p,trial,c,reason,automatic=False,paths=()):
    old=c.evidence.get("guided_review",{})
    record={"reason":reason,"automatic":automatic,"support":support(p,c),"paths":list(paths),
            "previous":old.get("previous",c.state),"graph_changes":0,
            "reference":p.assembly.board.reference.get("sha256","")}
    c.evidence["guided_review"]=record
    record["support"]=support(p,c)
    c.state="CONFIRMED" if c.category=="junction" and reason=="Existing branch" else "REJECTED"
    if c.state=="CONFIRMED":c.decision="covered"
    text=("Automatic" if automatic else "User")+" • "+reason+" • "+c.id+" • no contact changes"
    trial.audit.append(text)
    c.corrections.append(text)


def reopen(trial,c):
    record=c.evidence.pop("guided_review",{})
    c.state=record.get("previous","UNRESOLVED")
    if c.decision=="covered":c.decision="unknown"
    trial.audit.append("Reopened "+c.id)
    c.corrections.append("Review again")


def stale(p):
    ir=p.imported_schematic.ir
    if not ir.visual_review:return []
    match,_=rd.reference_result(p)
    return [c for c in ir.visual_review.candidates.values() if
            (r:=c.evidence.get("guided_review")) and (r["support"]!=support(p,c)
            or (r["automatic"] and not match))]


def auto_review(p):
    link=p.imported_schematic
    v=link.ir.visual_review
    if not v:return p
    trial=v.model_copy(deep=True)
    old=stale(p)
    for c in old:reopen(trial,trial.candidates[c.id])
    changed=bool(old)
    if rd.reference_result(p)[0] and compare_source(p)["connectivity_match"]:
        for c in rd.pending(v):
            if c.corrections or c.state!="UNRESOLVED":continue
            paths=covered_dot(link.ir,c)
            if paths:
                mark(p,trial,trial.candidates[c.id],"Existing branch",True,paths)
                changed=True
    if not changed:return p
    result=p.model_copy(deep=True)
    return rd.apply_source(result,trial)


def answer(p,keys,choice):
    ir=p.imported_schematic.ir
    trial=ir.visual_review.model_copy(deep=True)
    if not any(set(keys)=={d.id for d in group} for group in source_sets(trial)):
        raise ValueError("The drawing has changed. Select the current question again.")
    for key in keys:
        c=trial.candidates[key]
        if choice=="Not sure":
            if c.evidence.get("guided_review"):reopen(trial,c)
            continue
        if choice=="Existing branch":
            paths,names,nets=context(ir,c)
            if c.category!="junction" or len(nets)!=1 or not paths or len(names)<2:
                raise ValueError("This would need a wiring decision. Review the routes in the source editor.")
        elif choice=="Symbol only":
            hit=symbol_at(trial,c)
            if not hit:raise ValueError("Check the original mark in the source editor.")
            component=trial.candidates.get(hit.get("component"))
            pin=hit.get("pin")
            if not component or component.state!="CONFIRMED" or not any(n.domain==hit["domain"] and
                    any(t.reference==component.reference and t.pin==pin for t in n.pins) for n in ir.nets):
                raise ValueError("This symbol is not linked to a reviewed contact. Check it in the source editor.")
            if any(tuple(t)!=(component.id,pin) for t in c.evidence.get("attached_terminals",[])):
                raise ValueError("The fragment touches a different contact. Check the original paths.")
        else:raise ValueError("Use the source editor for a change of connectivity.")
        mark(p,trial,c,choice)
    candidate=p.model_copy(deep=True)
    if trial==ir.visual_review:return p
    rd.apply_source(candidate,trial)
    candidate.assembly.board.reviewed=False
    return board.finish(candidate)


def compatible(p,ref):
    c=p.imported_schematic.ir.components[ref]
    keys=[]
    for key in options(c):
        try:
            if mapping(c,key)==p.imported_schematic.pin_maps[ref]:keys.append(key)
        except ValueError:pass
    return tuple(keys)


def part_groups(p):
    groups=defaultdict(list)
    for ref,c in p.imported_schematic.ir.components.items():
        key=p.assembly.board.packages.get(ref)
        if key not in SHAPES:continue
        # A group shares only a footprint choice, never an inferred rating.
        groups[c.kind,key,compatible(p,ref)].append(ref)
    return [tuple(sorted(g)) for g in groups.values()]


def choose(p,refs,key):
    b=p.assembly.board
    if not any(set(refs)<=set(g) for g in part_groups(p)) or any(key not in compatible(p,r) for r in refs):
        raise ValueError("Choose parts with matching bodies and lead arrangements.")
    if all(b.packages[r]==key for r in refs):return p
    changed=board.refit(p,{r:key for r in refs},b.columns,b.rows,False)
    changed.assembly.board.audit.append("Selected "+SHAPES[key].name+" for "+", ".join(refs))
    return changed


def identical_parts(p,ref):
    """Candidates for an explicit same-part AND same-stress declaration."""
    ir=p.imported_schematic.ir
    b=p.assembly.board
    component=ir.components[ref]
    if component.kind not in ("resistor","capacitor","polarized_capacitor") or component.normalized_value is None:
        return []
    group=next((g for g in part_groups(p) if ref in g),())
    return [r for r in group if r!=ref and r not in b.reviews and
            ir.components[r].normalized_value==component.normalized_value and
            ir.components[r].properties.get("MPN")==component.properties.get("MPN")]


def assign(p,ref,entry,others=()):
    if others and not set(others)<=set(identical_parts(p,ref)):
        raise ValueError("Record these parts individually. Their specifications differ.")
    candidate=p.model_copy(deep=True)
    for r in (ref,*others):
        checked=rd.evidence(candidate,r,entry.description,entry.rating,entry.stress)
        if entry.package and entry.package!=candidate.assembly.board.packages.get(r):
            raise ValueError("Footprint changed. Check the physical part again.")
        copy=entry.model_copy(update={"signature":checked.signature})
        rd.record(candidate,r,copy)
    return candidate


def questions(p,rows):
    v=p.imported_schematic.ir.visual_review
    result=[]
    for group in source_sets(v):
        c=group[0]
        title=("Supply symbol" if len(group)>1 else "Wire meeting point" if c.category in ("junction","crossing")
               else "Short line" if c.category=="path" else "Schematic mark")
        if c.evidence.get("attached_terminals"):
            part=v.candidates.get(c.evidence["attached_terminals"][0][0])
            if part:title+=" near "+part.reference
        result.append(Question(0,title,tuple(c.id for c in group),"mark",rd.BLOCK,
                               all(not v.needs_review(d) for d in group)))
    for x in rows:
        if x.section==rd.SOURCE and x.severity!=rd.INFO and not x.candidate and x.item!="Connectivity":
            title="Check the reference" if x.item=="Reference" else "Source conflict"
            if "supply and ground" in x.message:title=x.item+" • Check chip supply"
            result.append(Question(0,title,(x.item,),x.action,x.severity))
    for group in part_groups(p):
        key=p.assembly.board.packages[group[0]]
        todo=[x for x in rows if x.section==rd.PARTS and x.item in group and x.severity!=rd.INFO]
        result.append(Question(1,NAMES.get(key,SHAPES[key].name),group,"part",
                               rd.BLOCK if any(x.severity==rd.BLOCK for x in todo) else rd.REVIEW,not todo))
    for x in rows:
        if x.section==rd.PARTS and x.severity!=rd.INFO and not any(x.item in q.keys for q in result if q.stage==1):
            result.append(Question(1,"Unsupported part",(x.item,),x.action,x.severity))
        if x.section in (rd.BOARD,rd.ROUTES) and x.severity!=rd.INFO:
            result.append(Question(2,x.item,(x.item,),x.action,x.severity))
        if x.section==rd.MECH:
            name={"@board":"Board material and size","@wire":"Insulated jumpers","Final inspection":"Placement and clearances"}[x.item]
            result.append(Question(2,name,(x.item,),x.action,x.severity,x.severity==rd.INFO))
    result.extend([Question(3,"Review the build",("summary",),"summary",rd.INFO),
                   Question(4,"Generate instructions",("guide",),"guide",rd.INFO)])
    return result


def crossings(p):
    """Navigation hints for orthogonal projected overlaps, never electrical joins."""
    from .board_route import PITCH
    seen=defaultdict(list)
    result=[]
    for wire in p.wires.values():
        for a,b in zip(wire.controls,wire.controls[1:]):
            if a[2]!=b[2] or (a[0]!=b[0] and a[1]!=b[1]):continue
            axis=int(a[0]==b[0])
            x,y=(round(a[i]/PITCH) for i in range(2))
            end=round(b[axis]/PITCH)
            if abs(end-(x,y)[axis])>64:continue
            for i in range(min((x,y)[axis],end),max((x,y)[axis],end)+1):
                cell=(x,i) if axis else (i,y)
                if not min(a[axis],b[axis])<i*PITCH<max(a[axis],b[axis]):continue
                for wid,d,z in seen[cell]:
                    if wid!=wire.id and axis!=d:result.append((cell,wid,wire.id,z,a[2]))
                seen[cell].append((wire.id,axis,a[2]))
    return result
