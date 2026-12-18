"""Build proposals use the existing Project, Wire, SchematicIR and electrical analyzer."""
from collections import defaultdict
from hashlib import sha256
from math import dist
import json
from .model import Assembly,BoardPlan
from .assembly import Step,address,PITCH
from .board_parts import SHAPES,VARIANTS,definition,mapping,options
from .board_route import occupied,place,route,grid,Z,fan
from .electrical import pin
from .schematic_layout import generate_project,compare_source


def noop(*args):
    pass


def fingerprint(project):
    state=project.assembly.board
    items=[state.columns,state.rows,state.packages,state.reviewed,state.evidence,
           project.imported_schematic.model_dump(mode="json")]
    for group in (project.components,project.definitions,project.wires,project.named_nets,project.cables):
        items.append({k:v.model_dump(mode="json") for k,v in group.items()})
    return sha256(json.dumps(items,sort_keys=True).encode()).hexdigest()


def validate(project):
    """Check the actual editable wire paths, including hidden bends and lane changes."""
    state=project.assembly.board
    link=project.imported_schematic
    if project.cables or set(link.component_ids.values())!=set(project.components):
        raise ValueError("Review additional parts or cables before planning.")
    pads=occupied(project)
    if not compare_source(project)["connectivity_match"]:
        raise ValueError("The electrical graph differs from the source. Compare the wiring in Expert mode.")
    for ref,c in link.ir.components.items():
        part=project.components[link.component_ids[ref]]
        key=state.packages[ref]
        expected=definition(c,key)
        actual=project.definition_for(part)
        if (link.pin_maps[ref]!=mapping(c,key) or c.pin_map!=link.pin_maps[ref]
                or actual.terminals!=expected.terminals or actual.dimensions!=expected.dimensions
                or actual.properties.get("board_shape")!=key or part.passive_leads):
            raise ValueError(ref+" has a changed footprint or terminal map.")
    if set(project.named_nets)!=set(link.net_ids.values()):
        raise ValueError("Reconcile added or missing net references.")
    used=set()
    ids=set()
    for net in link.ir.nets:
        expected={(link.component_ids[p.reference],link.pin_maps[p.reference][p.pin]) for p in net.pins}
        named=project.named_nets[link.net_ids[net.id]]
        if (named.name!=(net.name or net.id) or named.domain!=net.domain
                or named.scope!=link.ir.source.sha256+':'+net.id
                or len(named.terminals)!=1 or pin(named.terminals[0]) not in expected):
            raise ValueError("Changed net identity or extra virtual connection on "+net.name)
        wires=link.generated_wires.get(net.id,[])
        if len(wires)!=max(0,len(expected)-1):
            raise ValueError("Missing or extra jumper on "+net.name)
        for wid in wires:
            w=project.wires.get(wid)
            if (not w or wid in ids or w.label!=net.name or pin(w.source) not in expected
                    or pin(w.destination) not in expected or pin(w.source)==pin(w.destination)):
                raise ValueError("Check both jumper endpoints and net identity on "+net.name)
            ids.add(wid)
            if (w.insulation_mm>1 or w.insulation_mm<=w.conductor_mm or w.insulation_material!="PVC"
                    or w.stripped_start_mm!=1.2 or w.stripped_end_mm!=1.2 or w.minimum_bend_radius_mm):
                raise ValueError("Review wire diameter, insulation, exposed ends and bend allowance.")
            points=project.wire_path(w)
            start,end=grid(points[0]),grid(points[-1])
            cells=[start,(*start[:2],1),*map(grid,points[2:-2]),(*end[:2],1),end]
            if (len(points)<4 or dist(points[1],fan(cells[1],cells[2]))>.001
                    or dist(points[-2],fan(cells[-2],cells[-3]))>.001):
                raise ValueError("A jumper misses its solder-side exit. Preview new routes.")
            for i,endpoint in ((0,w.source),(-1,w.destination)):
                if pads.get(cells[i][:2])!=pin(endpoint):
                    raise ValueError("Wire no longer meets its lead.")
            path=[cells[1]]
            for a,b in zip(cells[1:-2],cells[2:-1]):
                if sum(x!=y for x,y in zip(a,b))!=1:
                    raise ValueError("A wire segment leaves its insulated lane.")
                step=tuple((v>u)-(v<u) for u,v in zip(a,b))
                if max(abs(u-v) for u,v in zip(a,b))>64:
                    raise ValueError("Wire outside the board.")
                while path[-1]!=b:
                    path.append(tuple(u+v for u,v in zip(path[-1],step)))
            for x,y,z in path[1:-1]:
                cell=(x,y,z)
                if not (1<=x<state.columns-1 and 1<=y<state.rows-1 and 1<=z<len(Z)):
                    raise ValueError("Wire crosses the board material or edge clearance.")
                if (x,y) in pads or cell in used:
                    raise ValueError("Wire lane collision or blocked solder pad.")
                used.add(cell)
            for a,b in zip(path,path[1:]):
                edge=frozenset((a,b))
                if edge in used:raise ValueError("Overlapping wire segments.")
                used.add(edge)
    if ids!=set(project.wires):
        raise ValueError("Unassigned wires need review.")
    return ["Placed","Routed","Source graph matched","Grid and envelope clearances checked"]


def limitations(project):
    from .readiness import inspect,INFO,GUIDE
    return [x.item+" • "+x.message for x in inspect(project) if x.severity!=INFO and x.section!=GUIDE]


def source_limits(project):
    link=project.imported_schematic
    state=project.assembly.board
    ir=link.ir
    issues=[]
    if not ir.visual_review and ir.source.recognition!="structured":
        issues.append("Missing source review.")
    if ir.visual_review:
        from .visual_review import reconstruct
        from .readiness import source_groups
        try:
            reviewed=reconstruct(ir.source,ir.visual_review)
            if source_groups(reviewed)!=source_groups(ir) or set(ir.components)!=set(reviewed.components) or any(
                r not in reviewed.components or reviewed.components[r].pins!=c.pins or
                reviewed.components[r].value_text!=c.value_text for r,c in ir.components.items()):
                issues.append("Source review differs from stored electrical contacts.")
        except (KeyError,ValueError) as exc:issues.append(str(exc))
    if any("High-voltage" in s for s in link.warnings):
        issues.append("High-voltage assemblies are unsupported.")
    # The inspector reports ambiguous devices on their own references.
    if not project.wires or not ir.nets:
        issues.append("No connected source circuit.")
    if ir.components:
        if not any(n.domain=="power" for n in ir.nets):
            issues.append("A low-voltage supply must be identified before guided assembly.")
        if not ir.visual_review and compare_source(project)["review_modified_source"]:
            issues.append("Source edits require a new review.")
        if any(n.domain=="power" and n.name.upper() not in ("+5V","+3.3V","+9V") for n in ir.nets):
            issues.append("Only explicitly identified low-voltage supplies are supported.")
        members={(p.reference,p.pin):n for n in ir.nets for p in n.pins}
        for ref,c in ir.components.items():
            if (not ir.visual_review and c.confidence<1) or c.contact_states or any(
                (ref,p) not in members and not item.no_connect or
                (ref,p) in members and (item.no_connect or len(members[ref,p].pins)<2)
                for p,item in c.pins.items()):
                issues.append(ref+" has uncertain or floating connections.")
            if state.packages.get(ref) in VARIANTS:
                for p,role in (("4","signal_ground"),("6","power")):
                    if not members.get((ref,p)) or members[ref,p].domain!=role:
                        issues.append(ref+" needs a supply and ground review.")
            if c.kind=="polarized_capacitor":
                for p,t in c.pins.items():
                    net=members.get((ref,p))
                    if net and (t.function,net.domain) in (("positive","signal_ground"),("negative","power")):
                        issues.append(ref+" polarity needs independent checking.")
    return list(dict.fromkeys(issues))


def guide(project):
    state=project.assembly.board
    if state.fingerprint!=fingerprint(project):
        raise ValueError("Physical edits changed the plan. Preview new routes and check the source again.")
    validate(project)
    warnings=limitations(project)
    if warnings:raise ValueError(" • ".join(warnings))
    steps=[Step("Prepare isolated perfboard",f"Keep power disconnected. Check {state.columns} × {state.rows} separate pads at 2.54 mm pitch. A1 is lower left on the component face. Keep coordinates fixed when flipping.")]
    def contact(t):
        part=project.components[t.component_id]
        return part.name+" / "+t.terminal_id+" at "+address(grid(project.endpoint(t))[:2])
    for part in sorted(project.components.values(),key=lambda p:(project.definition_for(p).dimensions[2],p.name,p.id)):
        d=project.definition_for(part)
        orient="Pin 1 beside the dot. " if len(d.terminals)==8 else "Check the negative stripe. " if "negative" in d.terminals else ""
        holes=", ".join(p+" at "+address(grid(part.transform(pt))[:2]) for p,pt in sorted(d.terminals.items()))
        steps.append(Step("Fit "+part.name+" "+part.properties["source_value"],
            f"{d.name} · {part.orientation[2]:g}° from the component view. {orient}Insert {holes}. Check the markings before soldering.",part.id))
    for w in sorted(project.wires.values(),key=lambda w:(w.label,contact(w.source),contact(w.destination))):
        via=" → ".join(address((round(p[0]/PITCH),round(p[1]/PITCH)))+f" ({-p[2]-1.6:.1f} mm below)" for p in w.controls)
        steps.append(Step("Connect "+w.label,contact(w.source)+" to "+contact(w.destination)+
            ". Solder side • A1 at lower right when viewed from below. Keep labels fixed. Insulated jumper via "+via+". Keep exposed ends on their own pads.",w.id,True))
    steps.append(Step("Inspect unpowered","Check polarity and pin 1 from above. On the solder side, inspect each joint, continuity and isolation from adjacent pads. Keep power disconnected pending independent review.",underside=True))
    return steps


def step_evidence(project,step):
    from .readiness import digest
    b=project.assembly.board
    data=[step.key,b.columns,b.rows]
    if step.owner in project.wires:
        w=project.wires[step.owner]
        data.extend([w.model_dump(mode="json"),project.wire_path(w)])
        owners=[w.source.component_id,w.destination.component_id]
    elif step.owner in project.components:
        owners=[step.owner]
    else:
        owners=[]
        if step.underside:data.append(b.fingerprint)
    for key in owners:
        part=project.components[key]
        data.extend([part.model_dump(mode="json"),project.definition_for(part).model_dump(mode="json")])
    return digest(data)


def finish(project):
    a=project.assembly
    a.board.checks=validate(project)
    a.board.fingerprint=fingerprint(project)
    a.warnings=limitations(project)
    steps=[] if a.warnings else guide(project)
    a.instructions=[s.key for s in steps]
    a.completed=[s.key for s in steps if a.board.completed_evidence.get(s.key)==step_evidence(project,s)]
    if steps:
        a.board.completed_evidence={k:a.board.completed_evidence[k] for k in a.completed}
    a.index=min(a.index,max(0,len(a.instructions)-1))
    return project


def build(ir,choices,columns=42,rows=26,reviewed=False,progress=noop):
    if not 1<=len(ir.components)<=64 or sum(len(c.pins) for c in ir.components.values())>180:
        raise ValueError("Plan a section with up to 64 parts and 180 contacts.")
    ir=ir.model_copy(deep=True)
    library={}
    evidence={}
    for ref,c in ir.components.items():
        key=choices.get(ref)
        if key not in options(c):raise ValueError(ref+" needs a supported physical package.")
        library[ref]=definition(c,key)
        c.package_choice=ref
        c.pin_map=mapping(c,key)
        evidence[ref]=SHAPES[key].note
    project=generate_project(ir,library,True)
    project.assembly=Assembly(span=6,board=BoardPlan(columns=columns,rows=rows,packages=choices,
                              evidence=evidence,reviewed=reviewed))
    link=project.imported_schematic
    link.construction="isolated perfboard"
    for ref,c in link.ir.components.items():
        c.package_choice="grid."+choices[ref]
    link.warnings=[s for s in link.warnings if not s.startswith("Point-to-point concept")]
    place(project,progress)
    route(project,progress)
    return finish(project)


def refit(project,choices,columns,rows,reviewed,progress=noop):
    candidate=project.model_copy(deep=True)
    link=candidate.imported_schematic
    state=candidate.assembly.board
    state.columns,state.rows=columns,rows
    state.reviewed=reviewed
    for ref,key in choices.items():
        if state.packages[ref]==key:continue
        c=link.ir.components[ref]
        part=candidate.components[link.component_ids[ref]]
        if part.package_override or mapping(c,key)!=link.pin_maps[ref]:
            raise ValueError(ref+" needs a replacement layout. The previous layout was retained.")
        candidate.definitions[part.definition_id]=definition(c,key)
        c.package_choice="grid."+key
        state.packages[ref]=key
        state.evidence[ref]=SHAPES[key].note
    progress("Checking retained routes",0,1)
    return finish(candidate)


def reroute(project,progress=noop):
    candidate=project.model_copy(deep=True)
    if not compare_source(candidate)["connectivity_match"]:
        raise ValueError("Reconcile changed electrical connections before rerouting.")
    route(candidate,progress,False)
    candidate.assembly.board.reviewed=False
    return finish(candidate)


def bom(project):
    groups=defaultdict(list)
    state=project.assembly.board
    for ref,c in project.imported_schematic.ir.components.items():
        key=state.packages[ref]
        groups[c.kind,c.value_text,SHAPES[key].name,state.evidence[ref]].append(ref)
    rows=[(", ".join(sorted(refs)),family,value,str(len(refs)),package,note)
          for (family,value,package,note),refs in sorted(groups.items())]
    rows.append(("Board","Isolated pads",f"{state.columns} × {state.rows}","1",
                 f"{state.columns*PITCH:.2f} × {state.rows*PITCH:.2f} × 1.6 mm","Verify stock and drill size"))
    if project.wires:
        length=sum(dist(a,b) for w in project.wires.values() for a,b in zip(project.wire_path(w),project.wire_path(w)[1:]))
        gauges=sorted({f"{w.awg} AWG" if w.custom_conductor_mm is None else f"{w.conductor_mm:g} mm" for w in project.wires.values()})
        rows.append(("Jumpers","Insulated",f"{length:.1f} mm routed",str(len(project.wires)),", ".join(gauges),"Excludes cut allowance"))
    return rows
