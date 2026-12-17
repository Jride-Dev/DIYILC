"""Read-only functional groups projected from electrical.analyze and source pin maps."""
from dataclasses import dataclass
import math
import re

from .electrical import analyze, pin
from .schematic_layout import compare_source


def positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def impedance(r, c, hz):
    if not all(positive(x) for x in (r,c,hz)):
        raise ValueError('Positive resistance, capacitance and frequency required.')
    denominator = math.tau * hz * c
    if not positive(denominator) or not math.isfinite(1/denominator):
        raise ValueError('Frequency or capacitance outside numeric range.')
    return complex(r, -1 / denominator)


def reflected_load(ratio, load):
    """Ideal Nprimary/Nsecondary for the selected pair, with a supplied complex load."""
    if not positive(ratio) or not all(math.isfinite(x) for x in (load.real,load.imag)):
        raise ValueError('Supply the applicable turns ratio and complex load.')
    result = ratio ** 2 * load
    if not all(math.isfinite(x) for x in (result.real,result.imag)):
        raise ValueError('Reflected load outside numeric range.')
    return result


def field(c, name):
    return next((str(v).strip() for k,v in c.properties.items() if k.casefold()==name.casefold()), '')


def scalar(text, unit):
    match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*'+unit, text, re.I)
    if match:
        value = float(match[1])
        if positive(value):
            return value


def limits(r, c):
    notes = []
    for component, rating, stress, unit in ((r,'Power','Dissipation','W'),(c,'Voltage','Peak voltage','V')):
        limit = scalar(field(component,rating),unit)
        actual = scalar(field(component,stress),unit)
        if not limit:
            notes.append(f'{component.reference} {rating.lower()} rating unknown')
        if not actual or not field(component,'Stress source'):
            notes.append(f'{component.reference} {stress.lower()} requires independent evidence')
        if actual and limit and actual >= limit:
            notes.append(f'{component.reference} reported stress meets or exceeds {rating.lower()} rating')
    if c.kind == 'polarized_capacitor':
        notes.append('Polarized capacitor • verify bias, polarity and reverse excursions')
    notes.append('Engineering review required • ratings, heat, support, clearance and routing are not certified.')
    return tuple(notes)


def winding(role):
    token = re.sub(r'[\s_-]+','',role.casefold())
    if re.fullmatch(r'(primary|pri|p)(1|2|a|b|\+)?', token) or token in ('plate1','plate2','anode1','anode2'):
        return 'primary'
    if token in ('ct','primaryct','prict','centertap','primarycentertap','b+'):
        return 'center tap'
    if token in ('common','com','return','speakerreturn','secondarycommon','seccom','0ohm','0ω'):
        return 'common'
    if re.fullmatch(r'(sec|secondary|s)(1|2|a|b|tap)?|(sec|secondary|tap)?\d+(ohms?|ω)', token):
        return 'secondary'
    return 'unknown'


@dataclass(frozen=True)
class Group:
    refs: tuple[str,str]
    ids: tuple[str,str]
    values: tuple[float|None,float|None]
    location: str
    purpose: str
    evidence: tuple[str,...]
    checks: tuple[str,...]
    wires: tuple[str,...]
    endpoints: tuple
    status: str


@dataclass(frozen=True)
class Review:
    status: str
    groups: tuple = ()
    questions: tuple = ()


def classify(side, speaker, r, c, values):
    names = {field(part,'Function').casefold() for part in (r,c)} - {''}
    if len(names)>1 or not all(map(positive,values)):
        return 'Purpose unresolved'
    tag = next(iter(names),'')
    if side == 'primary':
        if tag in ('conjunctive filter','corrective filter'):
            return 'Conjunctive filter'
        if tag in ('snubber','damping','rc snubber'):
            return 'Primary RC snubber'
        return 'Primary damping or corrective filter • intent unresolved'
    if side == 'secondary' and tag in ('','zobel','boucherot','impedance compensation'):
        return 'Secondary Zobel candidate' if tag or speaker else 'Secondary RC • intent unresolved'
    if speaker and not side and tag in ('','zobel','impedance compensation','boucherot'):
        return 'Loudspeaker impedance compensation'
    return 'Purpose unresolved'


def inspect(project):
    link = project.imported_schematic
    if not link:
        return Review('An imported source with pin evidence is required.')
    ir = link.ir
    visual = ir.source.recognition == 'manual_assisted'
    session = ir.visual_review
    if visual and (not session or session.provisional or session.unresolved_count() or ir.issues
                   or any(c.state=='CONFIRMED' and c.category in ('crossing','junction') and c.decision=='unknown'
                          for c in session.candidates.values() if c.page in session.selected_pages)):
        return Review('Blocked • resolve the image connections before identifying networks.')
    comparison = compare_source(project)
    match = comparison['connectivity_match']
    if visual and not match:
        return Review('Blocked • image review and layout differ.')
    graph = analyze(project)
    if graph.invalid_endpoints or graph.diagnostics:
        return Review('Blocked • repair invalid connections first.')
    status = ('Source reviewed' if visual else 'Structured source matches layout')
    if not match or ir.issues or comparison['review_modified_source']:
        status = 'Provisional • review source differences'
    # Index existing connected sets only. Never traverse an element or a winding.
    nets = {endpoint:i for i,net in enumerate(graph.nets) for endpoint in net}
    labels = {}
    for named in project.named_nets.values():
        for t in named.terminals:
            labels.setdefault(nets.get(pin(t)),set()).add(f'{named.name} ({named.domain})')
    roles, elements, transformers, speakers = {}, {}, {}, []
    for ref,c in ir.components.items():
        cid = link.component_ids.get(ref)
        if cid not in project.components:
            continue
        points = {}
        for number, source_pin in c.pins.items():
            endpoint = cid,link.pin_maps.get(ref,{}).get(number)
            if endpoint in nets:
                points[endpoint] = nets[endpoint]
                roles[endpoint] = (ref,number,source_pin.function)
        if c.kind in ('transformer','output_transformer'):
            transformers[ref] = points
        if c.kind == 'loudspeaker' and len(points)==2:
            speakers.append((ref,set(points.values())))
        if c.kind in ('resistor','capacitor','polarized_capacitor') and len(points)==2:
            for a,b in (tuple(points),tuple(reversed(points))):
                elements[a] = (b,c)
    groups, questions = [], []
    for joint,(outer,r) in elements.items():
        if r.kind != 'resistor':
            continue
        middle = graph.nets[nets[joint]]
        if len(middle)!=2:
            continue
        peer = middle[1] if middle[0]==joint else middle[0]
        if peer not in elements:
            continue
        far,c = elements[peer]
        if c.kind not in ('capacitor','polarized_capacitor'):
            continue
        ends = {nets[outer],nets[far]}
        if len(ends)!=2 or nets[joint] in ends:
            continue
        ids = outer[0],far[0]
        values = (project.components[ids[0]].properties.get('resistance_ohms'),
                  project.components[ids[1]].properties.get('capacitance_farads'))
        evidence = []
        loads = [ref for ref,pair in speakers if pair == ends]
        names = [{name.split(' (')[0].upper() for name in labels.get(n,())} for n in sorted(ends)]
        speaker_label = any(a & {'SPK+','SPK_OUT','SPEAKER+'} and b & {'SPK-','SPK_RETURN','SPEAKER-'}
                            for a,b in (names,names[::-1]))
        if speaker_label:
            evidence.append('Speaker output and return labels • actual load unknown')
        for ref in loads:
            evidence.append(f'{ref} loudspeaker • {ir.components[ref].value_text} • frequency dependence unknown')
        associations = []
        for ref,points in transformers.items():
            hits = [p for p,n in points.items() if n in ends]
            if not hits:
                continue
            component = ir.components[ref]
            kinds = {winding(roles[p][2]) for p in hits}
            side = 'unresolved winding'
            if len(hits)==2 and {points[p] for p in hits}==ends:
                if kinds == {'primary'} and not loads:
                    side = 'primary'
                elif kinds in ({'secondary','common'},{'secondary'}):
                    side = 'secondary'
                elif kinds == {'primary','center tap'}:
                    side = 'partial primary'
            if component.kind != 'output_transformer' and not loads:
                side = 'unresolved winding'
            associations.append((ref,side))
            evidence.append(ref+' • '+', '.join(f'{roles[p][1]} {roles[p][2]} ({winding(roles[p][2])})' for p in points))
            evidence.extend(f'{ref} {k} = {v}' for k,v in component.properties.items() if v)
            for point,n in points.items():
                for text in labels.get(n,()):
                    feedback = ' • feedback label' if re.search(r'\b(nfb|negative feedback)\b',text,re.I) else ''
                    evidence.append(f'{ref}.{roles[point][1]} → {text}{feedback}')
        for n in sorted(ends):
            evidence.append(' / '.join(sorted(labels.get(n,())))+' • '+', '.join(
                '.'.join(roles[p][:2])+' '+roles[p][2] for p in graph.nets[n] if p in roles))
        side = associations[0][1] if len(associations)==1 else ('ambiguous' if associations else '')
        location = ', '.join(' '.join(a) for a in associations) or ('Speaker terminals' if loads else 'No established output location')
        if speaker_label and not associations and not loads:
            location = 'Labeled speaker output and return'
        purpose = classify(side, loads or speaker_label, r, c, values)
        if status.startswith('Provisional'):
            purpose = 'Purpose unresolved'
        wires = tuple(k for k,w in project.wires.items() if w.source and w.destination
                      and nets.get(pin(w.source)) in ends | {nets[joint]})
        groups.append(Group((r.reference,c.reference),ids,values,location,purpose,tuple(evidence),
                            limits(r,c),wires,(outer,joint,peer,far),status))
    # Only surface an explicit documented expectation on the exact terminal pair.
    if not visual and not status.startswith('Provisional'):
        for ref,points in transformers.items():
            c = ir.components[ref]
            expected = field(c,'Expected RC pins').split(',')
            doc = field(c,'Design reference')
            pins = {roles[p][1]:p for p in points}
            if c.kind!='output_transformer' or len(expected)!=2 or not doc:
                continue
            pair = [pins.get(s.strip()) for s in expected]
            if None in pair or len({points[p] for p in pair}) != 2:
                continue
            if {winding(roles[p][2]) for p in pair} not in ({'primary'},{'common','secondary'}):
                continue
            if not any({nets[g.endpoints[0]],nets[g.endpoints[-1]]} == {points[p] for p in pair} for g in groups):
                questions.append(f'{ref} • {doc} specifies an RC check at pins {", ".join(expected)}. No simple series pair detected there. Verify the drawing and design revision.')
    return Review(status,tuple(groups),tuple(questions))


def inspection_steps(project, group):
    """Reuse guide step owners, but never authorize installation of an amplifier."""
    from .assembly import Step
    for ref,cid in zip(group.refs,group.ids):
        part = project.components[cid]
        definition = project.definition_for(part)
        package = definition.physical_package
        verified = package and package.verification == 'verified'
        status = 'Verified footprint' if verified else 'Provisional model'
        yield Step('Check '+ref+' • '+str(part.properties.get('source_value','')),
                   f'{status} at {part.position} mm, orientation {part.orientation}°. '
                   'Compare lead positions, ratings and mounting with part documentation.',cid)
    for key in group.wires:
        wire = project.wires[key]
        def endpoint(t):
            return project.components[t.component_id].name+'.'+t.terminal_id
        yield Step('Check '+wire.label+' • '+endpoint(wire.source)+' → '+endpoint(wire.destination),
                   f'Compare the modeled path with the drawing. {project.wire_path(wire)} mm',key)
