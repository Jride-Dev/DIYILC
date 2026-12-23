"""Evidence for unpowered documentation. Project wires remain the only physical graph."""
from dataclasses import dataclass
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from .board_parts import SHAPES, VARIANTS, TI
from .schematic_layout import compare_source
from .schematic_values import potentiometer, normalize_value

SOURCE="Electrical source"
PARTS="Component packages"
BOARD="Board and placement"
ROUTES="Physical wiring"
MECH="Mechanical constraints"
GUIDE="Assembly instructions"
BLOCK="Blocking"
REVIEW="Review required"
INFO="Information"
UNITS={"resistor":"W","potentiometer":"W","capacitor":"V","polarized_capacitor":"V",
       "pin_header":"A","mono_jack":"A"}
PREFIX="PROVISIONAL visual reconstruction: unresolved regions/connections remain ("


@dataclass(frozen=True)
class Issue:
    section: str
    item: str
    severity: str
    status: str
    message: str
    action: str
    evidence: str
    owner: str=""
    candidate: str=""


def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def pending(session):
    if not session:return []
    return [c for c in session.candidates.values() if session.needs_review(c)]


def reconcile(project):
    """Upgrade derived metadata only. A stale layout cannot regain a valid seal."""
    from .board import fingerprint
    a=project.assembly
    if not a or not a.board or not project.imported_schematic:return
    b=a.board
    link=project.imported_schematic
    ir=link.ir
    changes=[]
    missing=[]
    for ref,c in ir.components.items():
        if c.kind!="potentiometer":continue
        value,letter=potentiometer(c.value_text)
        if value is None:continue
        part=project.components.get(link.component_ids.get(ref))
        if not part or part.properties.get("source_value")!=c.value_text:continue
        if c.normalized_value is None and part.properties.get("resistance_ohms") in (None,value):
            missing.append((c,part,value,letter))
    count=len(pending(ir.visual_review))
    stale=[s for s in ir.issues+link.warnings+a.warnings if ir.visual_review and s.startswith(PREFIX)
           and (not count or s!=PREFIX+str(count)+")")]
    old=not b.reviews and (bool(a.instructions) or any(s.startswith(("Image evidence needs","Check footprints","A device variant")) for s in a.warnings))
    if not (missing or stale or old or (ir.visual_review and ir.visual_review.provisional!=bool(count))):return
    current=b.fingerprint==fingerprint(project)
    for c,part,value,letter in missing:
        c.normalized_value,c.normalized_unit=value,"Ω"
        if letter:c.properties["taper_mark"]=letter
        part.properties["resistance_ohms"]=value
        stale.append(c.reference+": value not normalized: "+c.value_text)
        changes.append(f"{c.reference} • {c.value_text} parsed as {value:g} Ω. Marking retained.")
    for rows in (ir.issues,link.warnings,a.warnings):
        rows[:]=[s for s in rows if s not in stale]
    if ir.visual_review:
        ir.visual_review.provisional=bool(count)
        if count and PREFIX+str(count)+")" not in ir.issues:
            ir.issues.append(PREFIX+str(count)+")")
        changes.append(f"Recounted {count} open source detections from saved evidence.")
    b.audit.extend(changes)
    if current:
        b.fingerprint=fingerprint(project)
        from .board import limitations
        a.warnings=limitations(project)
        if old and a.instructions and a.warnings:
            b.audit.append("Legacy checkmarks retained for review. Actual hardware evidence is required.")
            a.instructions=[]


def partition(ir):
    return sorted(sorted(t.reference+":"+t.pin for t in n.pins) for n in ir.nets if n.pins)


def read_reference(project,path):
    """Compare complete, disjoint groups of source contacts. Never import decisions."""
    from .schematic_import import read_source
    path=Path(path)
    if path.stat().st_size>20_000_000:raise ValueError("Reference exceeds 20 MB.")
    raw=path.read_bytes()
    ir=project.imported_schematic.ir
    sha=sha256(raw).hexdigest()
    if sha==ir.source.sha256:raise ValueError("Choose a separate transcription or netlist.")
    if path.suffix.lower()==".json":
        data=json.loads(raw)
        groups=data.get("nets") if isinstance(data,dict) else None
        if not isinstance(groups,list) or not groups or any(not isinstance(g,list) or not g or
                any(not isinstance(t,str) or ":" not in t for t in g) for g in groups):
            raise ValueError("Expected nets containing groups of reference:pin strings.")
        groups=sorted(sorted(g) for g in groups)
    else:
        other=read_source(path)
        if other.source.recognition!="structured":raise ValueError("Use a structured reference.")
        groups=partition(other)
    flat=[t for g in groups for t in g]
    if not flat or len(flat)!=len(set(flat)):raise ValueError("Empty reference or duplicate terminal.")
    return {"file":path.name,"sha256":sha,"nets":groups}


def reference_result(project):
    record=project.assembly.board.reference
    if not record:return None,[]
    if not record.get("file") or len(str(record.get("sha256","")))!=64:return False,[]
    actual=partition(project.imported_schematic.ir)
    expected=record.get("nets",[])
    if actual and actual==expected:return True,[]
    return False,[g for g in actual if g not in expected]+[g for g in expected if g not in actual]


def binding(p,ref):
    b=p.assembly.board
    link=p.imported_schematic
    if ref=="@board":return digest([b.columns,b.rows,b.pitch,b.hole,b.pad,b.thickness])
    if ref=="@wire":
        return digest({k:[w.awg,w.custom_conductor_mm,w.insulation_material,w.insulation_mm,
                          w.stripped_start_mm,w.stripped_end_mm,w.label] for k,w in p.wires.items()})
    c=link.ir.components[ref]
    part=p.components[link.component_ids[ref]]
    d=p.definition_for(part)
    return digest([b.packages[ref],c.value_text,c.kind,link.pin_maps[ref],d.dimensions,d.terminals,
                   sorted((n.name,n.domain,t.pin) for n in link.ir.nets for t in n.pins if t.reference==ref)])


def unit(p,ref):
    if ref=="@board":return ""
    if ref=="@wire":return "A"
    return UNITS.get(p.imported_schematic.ir.components[ref].kind,"")


def evidence(p,ref,description,rating=None,stress=None):
    """User-supplied data and explicit confirmation of the displayed footprint."""
    from .model import FitReview
    if not description.strip():raise ValueError("Enter a part or stock identifier and evidence.")
    if unit(p,ref):
        if not all(v is not None and isfinite(v) and v>0 for v in (rating,stress)):
            raise ValueError("Enter a positive rating and expected maximum stress, or leave this item open.")
        if stress>rating:raise ValueError("The expected stress exceeds the selected rating.")
        if unit(p,ref)=="V":
            rails=[n for n in p.imported_schematic.ir.nets if any(t.reference==ref for t in n.pins)]
            if any(n.domain=="signal_ground" for n in rails):
                for n in rails:
                    if n.domain!="power":continue
                    try:nominal=abs(normalize_value(n.name,"V"))
                    except ValueError:continue
                    if stress<nominal:raise ValueError("Expected maximum is below the labeled supply across this capacitor.")
    return FitReview(description=description.strip(),rating=rating,stress=stress,signature=binding(p,ref))


def valid_review(p,ref):
    entry=p.assembly.board.reviews.get(ref)
    if not entry:return False
    try:
        if entry.package and entry.package!=p.assembly.board.packages.get(ref):return False
        if entry.dimensions and entry.dimensions!=SHAPES[entry.package].size:return False
        return entry.signature==evidence(p,ref,entry.description,entry.rating,entry.stress).signature
    except (ValueError,KeyError):return False


def source_owner(p,c):
    link=p.imported_schematic
    v=link.ir.visual_review
    if c.reference in link.component_ids:return link.component_ids[c.reference]
    for key,pin in c.endpoints or c.evidence.get("attached_terminals",[]):
        if key in v.candidates:
            return link.component_ids.get(v.candidates[key].reference,"")
    if not c.points:return ""
    # Only an exact observed vertex is a localization hint. Never connect by proximity.
    for route in v.candidates.values():
        if route.page!=c.page or route.category!="path" or route.state!="CONFIRMED":continue
        if c.points[0] not in route.points and not any(tuple(pt)==c.points[0] for seg in
                route.evidence.get("source_segments",[]) for pt in seg):continue
        for key,pin in route.endpoints:
            if key not in v.candidates:continue
            ref=v.candidates[key].reference
            for n in link.ir.nets:
                if any(t.reference==ref and t.pin==pin for t in n.pins):
                    return next(iter(link.generated_wires.get(n.id,[])),"")
    return ""


def inspect(p):
    from .board import validate,fingerprint
    from .board_route import occupied
    a=p.assembly
    b=a.board
    link=p.imported_schematic
    ir=link.ir
    v=ir.visual_review
    rows=[]
    def add(*args):rows.append(Issue(*args))
    add(SOURCE,"Recognition",INFO,"Source reviewed" if v else "Structured",
        f"{len(ir.components)} parts and {len(ir.nets)} source nets. "+("Image import." if v else "Structured import."),
        "Show source",ir.source.filename+" • "+ir.source.sha256)
    open_items=pending(v)
    if v:
        from .guided import stale
        open_items.extend(c for c in stale(p) if c not in open_items)
        for c in v.candidates.values():
            record=c.evidence.get("guided_review")
            if record and c not in open_items and c.page in v.selected_pages:
                add(SOURCE,c.category.title()+" "+c.id[:8],INFO,
                    "Automatically covered" if record["automatic"] else "User reviewed",
                    record["reason"]+" • no contact changes","Review detection",
                    f"Page {c.page+1} • {c.points[:1]} • "+c.id+" • "+str(record),source_owner(p,c),c.id)
    for index,c in enumerate(open_items,1):
        point=c.points[0] if c.points else c.bounds[:2]
        label="Fragment" if c.evidence.get("fragment") else c.category.title()
        detail=c.evidence.get("classification") or c.method
        add(SOURCE,label+f" {index}",BLOCK,"Review required",
            f"Page {c.page+1} near ({point[0]:.1f}, {point[1]:.1f}). Check the original drawing.",
            "Review detection",str(detail)+" • "+c.id+" • "+", ".join(c.unresolved),source_owner(p,c),c.id)
    add(SOURCE,"Connectivity",BLOCK if open_items else INFO,"Review required" if open_items else "Source reviewed",
        f"{len(open_items)} open detections. "+(f"{sum(c.category=='path' and c.state=='CONFIRMED' and c.page in v.selected_pages for c in v.candidates.values())} confirmed paths." if v else "Netlist connections imported."),
        "Show source","Review status is separate from electrical agreement.")
    match,delta=reference_result(p)
    add(SOURCE,"Reference",BLOCK if match is False or (v and match is None) else INFO,
        {True:"Checked against reference",False:"Blocked",None:"Not supplied"}[match],
        {True:"Contact groups agree with the supplied reference.",False:"Contact groups differ. Reconcile the source.",None:"No independent contact comparison. Supply a separate netlist if available."}[match],
        "Compare reference",str(b.reference.get("file",""))+" "+str(b.reference.get("sha256",""))+" "+str(delta[:8]))
    for msg in ir.issues:
        if v and msg.startswith(PREFIX):continue
        add(SOURCE,msg.split(":")[0],BLOCK,"Blocked",msg,"Show source","Source import")
    try:
        result=compare_source(p)
        ok=result["connectivity_match"]
        add(ROUTES,"Electrical graph",INFO if ok else BLOCK,"Verified within model" if ok else "Blocked",
            "Contact groups match the imported graph." if ok else "Missing or unintended electrical connections.",
            "Show comparison",str({k:result[k] for k in ("issues","missing_nets","unexpected_nets")}))
    except (KeyError,ValueError) as exc:
        add(ROUTES,"Electrical graph",BLOCK,"Blocked","Repair missing terminals.","Show comparison",str(exc))
    for net in ir.nets:
        ids=link.generated_wires.get(net.id,[])
        for wid in ids:
            wire=p.wires.get(wid)
            owner=wid if wire else next((link.component_ids.get(t.reference,"") for t in net.pins),"")
            if not wire or wire.insulation_material!="PVC" or not wire.conductor_mm<wire.insulation_mm<=1:
                add(ROUTES,net.name or net.id,BLOCK,"Blocked","Missing jumper or unverified insulation.",
                    "Show 3D location",wid,owner)
    try:
        occupied(p)
        add(BOARD,"Placement",INFO,"Verified within model",f"{len(p.components)} placements on isolated pads.",
            "Focus issue",f"{b.columns} × {b.rows} holes at {b.pitch} mm")
    except (KeyError,ValueError) as exc:
        add(BOARD,"Placement",BLOCK,"Blocked",str(exc),"Focus issue","Body, lead and edge envelopes",
            next((part.id for part in p.components.values() if str(exc).startswith(part.name+" ")),""))
    try:
        validate(p)
        add(ROUTES,"Routing",INFO,"Verified within model",f"{len(p.wires)} jumpers routed to actual terminals.",
            "Show 3D location","Isolated pads, endpoints, placement, insulated lanes and crossings")
    except (KeyError,ValueError) as exc:
        add(ROUTES,"Routing",BLOCK,"Blocked",str(exc),"Preview routes","Inspect wire and pad clearances")
    for ref,c in ir.components.items():
        key=b.packages.get(ref)
        owner=link.component_ids.get(ref,"")
        candidate=c.properties.get("visual_candidate","")
        if key not in SHAPES or owner not in p.components:
            add(PARTS,ref,BLOCK,"Unresolved","Missing physical package.","Choose package",c.value_text,owner,candidate)
            continue
        shape=SHAPES[key]
        fit=valid_review(p,ref)
        status="User-specified physical part" if fit else "Generic concept model" if key in ("dip","socket","control","jack") else "Known generic footprint"
        u=unit(p,ref)
        label=shape.name+" • "+c.value_text
        detail=shape.note+" • "+str(shape.size)+" mm • "+str(link.pin_maps[ref])
        if fit:
            r=b.reviews[ref]
            detail+=" • "+r.description+(f" • maximum {r.stress:g} {u}, rating {r.rating:g} {u}" if u else "")
        if key in ("dip","socket"):
            add(PARTS,ref,BLOCK,"Unresolved","Select a supported IC variant. Socket fit alone cannot establish the IC.",
                "Choose package",detail,owner,candidate)
            continue
        if key in VARIANTS:
            rail=next((n.name for n in ir.nets if any(t.reference==ref and t.pin=="6" for t in n.pins)),"")
            try:voltage=normalize_value(rail,"V")
            except ValueError:voltage=None
            lo,hi=(5,18) if key=="LM386N-4" else (4,12)
            allowed=voltage is not None and lo<=voltage<=hi
            add(PARTS,ref,INFO if allowed else BLOCK,"Checked against reference" if allowed else "Blocked",
                f"{key} • pin 6 supply {rail or 'unknown'}. Recommended {lo}–{hi} V.","Choose package",
                "TI SNAS545D §6.3 "+TI,owner,candidate)
        need={"W":"power rating and dissipation","V":"voltage rating and maximum voltage","A":"current rating and load"}.get(u,"pin order and mounting")
        add(PARTS,ref,INFO if fit else REVIEW,status,
            label+(" • Review recorded" if fit else " • Check dimensions, fit, "+need+"."),
            "Record part",detail,owner,candidate)
        if c.kind=="polarized_capacitor":
            add(PARTS,ref,INFO,"Source polarity","Check the negative stripe against the mapped terminal.",
                "Show 3D location",str(link.pin_maps[ref]),owner,candidate)
        if c.kind=="potentiometer":
            value,mark=potentiometer(c.value_text)
            if value is not None and mark:
                convention=c.properties.get("taper_convention") or "unknown convention, taper provisional"
                add(PARTS,ref,INFO,"Source marking",f"{c.value_text} = {value:g} Ω • {mark}, {convention}.",
                    "Show source","No taper inferred from the letter.",owner,candidate)
    for ref,title,msg in (("@board","Board stock","Verify material, drill size, isolated pads and mounting space."),
                           ("@wire","Hookup wire","Verify gauge, insulation, voltage suitability and maximum current.")):
        checked=valid_review(p,ref)
        add(MECH,ref,INFO if checked else REVIEW,"User reviewed" if checked else REVIEW,
            title+" • "+(b.reviews[ref].description if checked else msg),"Record part",msg)
    if not b.reviewed or b.fingerprint!=fingerprint(p):
        add(MECH,"Final inspection",REVIEW,REVIEW,"Check pin order, polarity, spacing, mounting and thermal requirements.",
            "Review layout","Recheck after physical edits.")
    from .board import source_limits
    for msg in source_limits(p):
        ref=msg.split(" ")[0]
        add(SOURCE,ref if ref in ir.components else "Source constraints",BLOCK,"Blocked",msg,
            "Show comparison","Source or terminal constraint",link.component_ids.get(ref,""))
    count=sum(x.severity!=INFO for x in rows if x.item!="Connectivity")
    add(GUIDE,"Unpowered guide",BLOCK if count else INFO,"Blocked" if count else "Verified within model",
        f"{count} open checks. Inspect the proposal only." if count else "Ready for unpowered documentation. Verify hardware separately.",
        "Preview layout","No stress simulation or safety certification.")
    return rows


def summary(rows):
    todo=[x for x in rows if x.severity!=INFO and x.item!="Connectivity" and x.section!=GUIDE]
    parts={x.item for x in todo if x.section==PARTS}
    source=sum(bool(x.candidate) for x in todo if x.section==SOURCE)
    next_item=next((x for x in todo if x.severity==BLOCK),todo[0] if todo else None)
    return (f"{source} source detections • {len(parts)} parts to check • {len(todo)} open checks. "
            +("Next — "+next_item.item+" • "+next_item.action if next_item else "Follow the unpowered guide."))


def record(p,ref,entry):
    """Re-evaluate evidence without moving parts or editing routes."""
    from .board import fingerprint,finish
    a=p.assembly
    if a.board.fingerprint!=fingerprint(p):
        raise ValueError("Review the changed layout first. Keep placements and routes to check them.")
    if ref=="@reference":
        a.board.reference=entry
    else:
        a.board.reviews[ref]=entry
    a.board.audit.append("User supplied evidence for "+ref)
    return finish(p)


def source_groups(ir):
    # JSON key ordering can renumber generated display labels. Preserve explicit labels.
    explicit={c.net_name for c in ir.visual_review.candidates.values() if c.state=="CONFIRMED" and c.net_name}
    return {tuple(sorted((t.reference,t.pin) for t in n.pins)):
            ("" if n.name=="Reviewed net "+n.id.removeprefix("visual-net-") and n.name not in explicit
             else n.name,n.domain) for n in ir.nets}


def apply_source(p,session):
    """Accept metadata edits only if physical pin identities and net partition survive."""
    from .visual_review import reconstruct
    from .board import finish,fingerprint
    link=p.imported_schematic
    if p.assembly.board.fingerprint!=fingerprint(p):
        raise ValueError("Check edited placement and routes before updating the source.")
    trial=session.model_copy(deep=True)
    for item in trial.candidates.values():
        if item.evidence.get("guided_review") and (item.state in ("PROPOSED","UNRESOLVED")
                or item.decision in ("connected","unconnected")
                or (item.state=="REJECTED" and item.decision=="covered")):
            item.evidence.pop("guided_review")
            if item.decision=="covered":
                item.decision="unknown"
    trial.provisional=bool(pending(trial))
    fresh=reconstruct(link.ir.source,trial)
    def identity(ir):
        return {r:(c.kind,c.value_text,c.pins) for r,c in ir.components.items()}
    def nets(ir):
        return source_groups(ir)
    if identity(fresh)!=identity(link.ir) or nets(fresh)!=nets(link.ir):
        changed=[n.name or n.id for n in link.ir.nets if tuple(sorted((t.reference,t.pin) for t in n.pins)) not in nets(fresh)]
        raise ValueError("Electrical interpretation changed. Preview a replacement layout for changed pins or nets. Existing routes retained. "+", ".join(changed))
    link.ir.visual_review=trial
    for rows in (link.ir.issues,link.warnings):
        rows[:]=[m for m in rows if not m.startswith(PREFIX)]
    if trial.provisional:link.ir.issues.append(PREFIX+str(len(pending(trial)))+")")
    p.assembly.board.audit.append("Source review updated. Contact groups, names and pin identities unchanged.")
    return finish(p)
