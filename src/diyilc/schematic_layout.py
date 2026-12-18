"""Reviewed source circuits become ordinary projects; connectivity stays in electrical.analyze."""
import math
import json
from .model import Project, Definition, ElectricalSpecification, Terminal, Wire, NamedNet
from .schematic_ir import ImportedSchematic
from .electrical import analyze


def package_candidates(component, library):
    """Only explicit MPN fields qualify as automatic manufacturer matches."""
    mpn=next((v for k,v in component.properties.items() if k.casefold() in ('mpn','manufacturer part number','manufacturer_part_number')),None)
    return [key for key,d in library.items() if mpn and d.manufacturer_product and d.manufacturer_product.part_number==mpn]


def compatible_packages(component,library):
    tokens={'resistor':('resistor',),'capacitor':('capacitor',),'polarized_capacitor':('capacitor',),'battery':('battery',),'mono_jack':('jack',),'stereo_jack':('jack',),'potentiometer':('potentiometer','pot-'),'humbucker':('pickup',),'single_coil_pickup':('pickup',),'selector':('switch',),'npn':('to92','to-92','transistor'),'pnp':('to92','to-92','transistor'),'diode':('diode',),'led':('led',),'ic':('dip','ic'),'opamp':('dip','ic')}.get(component.kind,())
    return [key for key,d in library.items() if len(d.terminals)==len(component.pins) and (not tokens or any(t in (key+' '+d.name+' '+d.category).lower() for t in tokens))]


def generate_project(ir, library=None, acknowledged=False, preset='general'):
    ir=type(ir).model_validate(ir.model_dump())
    if not ir.components:raise ValueError('No reconstructed components; manual tracing is required')
    if not acknowledged:raise ValueError('Review and acknowledge provisional packages and source pin identities first')
    library=library or {};project=Project(name=ir.source.filename+' — imported',instrument_type=preset)
    link=ImportedSchematic(ir=ir,component_ids={},pin_maps={},net_ids={},generated_wires={},preset=preset,acknowledged_provisional=True)
    project.imported_schematic=link
    definitions=[]
    for index,(ref,c) in enumerate(ir.components.items()):
        if not c.pins:raise ValueError(ref+': source has no explicit pin inventory')
        if c.package_choice:
            if c.package_choice not in library:raise ValueError(ref+': unknown physical package')
            d=library[c.package_choice].model_copy(deep=True)
            mapping=c.pin_map
            if set(mapping)!=set(c.pins) or len(set(mapping.values()))!=len(mapping) or not set(mapping.values())<=set(d.terminals):
                raise ValueError(ref+': an explicit one-to-one source-to-package pin map is required')
            if len(mapping)!=len(d.terminals):raise ValueError(ref+': package pin inventory differs from source')
        else:
            # A neutral module is an editable envelope, never a guessed TO-92/DIP or verified model.
            width=max(16,4*math.ceil(len(c.pins)/2));height=10
            terminals={pin:((-width/2-2 if i%2==0 else width/2+2),4*(i//2)-2*math.floor((len(c.pins)-1)/2),2) for i,pin in enumerate(c.pins)}
            d=Definition(name=ref,category='Imported / provisional',shape='module',dimensions=(width,height,6),terminals=terminals,
                         properties={'source_kind':c.kind,'package_status':'unresolved; generic envelope'},color='#85858f',
                         electrical_specification=ElectricalSpecification(id='source:'+ref,terminal_roles={p:v.function for p,v in c.pins.items()},contact_matrix=c.contact_states))
            mapping={p:p for p in c.pins}
            link.warnings.append(ref+': physical package unresolved; generic envelope')
        definitions.append((ref,c,d,mapping))
    pitch_x=max(max([d.dimensions[0],*[abs(p[0])*2 for p in d.terminals.values()]])+40 for _,_,d,_ in definitions)
    pitch_y=max(max([d.dimensions[1],*[abs(p[1])*2 for p in d.terminals.values()]])+40 for _,_,d,_ in definitions)
    for index,(ref,c,d,mapping) in enumerate(definitions):
        part=project.add('import:'+ref,d,(index%5)*pitch_x,(index//5)*pitch_y)
        part.name=ref;part.properties.update({'source_reference':ref,'source_value':c.value_text,'source_kind':c.kind})
        if d.states:part.properties.setdefault('position',1)
        if c.normalized_value is not None:
            key={'Ω':'resistance_ohms','F':'capacitance_farads','H':'inductance_h','V':'voltage_v'}[c.normalized_unit]
            part.properties[key]=c.normalized_value
        link.component_ids[ref]=part.id;link.pin_maps[ref]=mapping.copy()
        part.properties['reviewed_pin_map']=json.dumps(mapping,sort_keys=True)
        link.package_pin_roles[ref]=d.electrical_specification.terminal_roles.copy() if d.electrical_specification else {}
        scale=1 if ir.source.recognition=='manual_assisted' else 8
        link.diagram_positions[ref]=tuple(v*scale for v in c.position) if c.position else ((index%4)*180,(index//4)*180)
    for net in ir.nets:
        endpoints=[Terminal(component_id=link.component_ids[p.reference],terminal_id=link.pin_maps[p.reference][p.pin]) for p in net.pins]
        if not endpoints:continue
        named=NamedNet(name=net.name or net.id,domain=net.domain,scope=ir.source.sha256+':'+net.id,terminals=endpoints[:1])
        project.named_nets[named.id]=named;link.net_ids[net.id]=named.id;link.generated_wires[net.id]=[]
        for first,second in zip(endpoints,endpoints[1:]):
            a,b=project.endpoint(first),project.endpoint(second)
            # Escape horizontally beyond each own provisional envelope, then above the layout.
            def escape(t,p):
                part=project.components[t.component_id];w=project.definition_for(part).dimensions[0]
                return (part.position[0]+(-w/2-8 if p[0]<part.position[0] else w/2+8),p[1],p[2])
            ea,eb=escape(first,a),escape(second,b)
            ceiling=max(p.position[2]+project.definition_for(p).dimensions[2] for p in project.components.values())+15
            function='power' if net.domain=='power' else 'ground' if net.domain.endswith('ground') or net.domain=='protective_earth' else 'signal'
            wire=Wire(source=first,destination=second,label=net.name,electrical_function=function,controls=[ea,(*ea[:2],ceiling),(*eb[:2],ceiling),eb])
            project.wires[wire.id]=wire;link.generated_wires[net.id].append(wire.id)
    if any(c.kind in ('tube','multi_section_tube','pentode','tube_socket','power_transformer','output_transformer') or c.normalized_unit=='V' and c.normalized_value is not None and abs(c.normalized_value)>50 for c in ir.components.values()):
        link.warnings.append('High-voltage circuit: placement is provisional; insulation, discharge, creepage and safety are not validated')
    link.warnings.append('Point-to-point concept: verify lead exits, routing, mechanical clearances and wire ratings before construction')
    link.warnings.extend(ir.issues)
    return Project.model_validate(project.model_dump())


def compare_source(project):
    link=project.imported_schematic
    if link is None:raise ValueError('Project has no imported source')
    # Compare external source nets independently of switch position. Existing graph is authoritative.
    external=project.model_copy(deep=True)
    for d in external.definitions.values():d.states=[]
    graph=analyze(external);reverse={};issues=[]
    expected=set();assigned=set()
    for ref,c in link.ir.components.items():
        cid=link.component_ids.get(ref);part=project.components.get(cid)
        if part is None:issues.append(ref+': component missing');continue
        if part.definition_id not in project.definitions:issues.append(ref+': definition missing');continue
        if part.properties.get('reviewed_pin_map')!=json.dumps(link.pin_maps.get(ref,{}),sort_keys=True):issues.append(ref+': reviewed pin mapping changed')
        specification=project.definition_for(part).electrical_specification
        if ref in link.package_pin_roles and (specification.terminal_roles if specification else {})!=link.package_pin_roles[ref]:issues.append(ref+': pin functions / polarity changed')
        if c.contact_states:
            expected_states=[[(link.pin_maps[ref][a],link.pin_maps[ref][b]) for a,b in state] for state in c.contact_states]
            if project.definitions[part.definition_id].states!=expected_states:issues.append(ref+': conditional switch contact states changed')
        if part.properties.get('source_value')!=c.value_text:issues.append(ref+': source value text changed')
        if c.normalized_value is not None:
            key={'Ω':'resistance_ohms','F':'capacitance_farads','H':'inductance_h','V':'voltage_v'}[c.normalized_unit]
            if part.properties.get(key)!=c.normalized_value:issues.append(ref+': electrical value changed')
        for p in c.pins:
            mapped=link.pin_maps.get(ref,{}).get(p);endpoint=(cid,mapped)
            if mapped not in project.definitions[part.definition_id].terminals:issues.append(ref+':'+p+': pin missing')
            reverse[endpoint]=ref+':'+p
    for net in link.ir.nets:
        named=project.named_nets.get(link.net_ids.get(net.id))
        if net.pins and (not named or named.name!=(net.name or net.id) or named.domain!=net.domain):issues.append(net.id+': net name or electrical domain changed')
        members=frozenset(p.reference+':'+p.pin for p in net.pins)
        if members:expected.add(members);assigned.update(members)
    expected.update(frozenset([ref+':'+p]) for ref,c in link.ir.components.items() for p in c.pins if ref+':'+p not in assigned)
    actual={frozenset(reverse.get(p,'(layout)'+p[0]+':'+p[1]) for p in net) for net in graph.nets};actual.discard(frozenset())
    missing=sorted([sorted(n) for n in expected-actual]);unexpected=sorted([sorted(n) for n in actual-expected])
    for ref,c in link.ir.components.items():
        for p,definition in c.pins.items():
            if definition.no_connect:
                endpoint=(link.component_ids.get(ref),link.pin_maps.get(ref,{}).get(p))
                if len(graph.net_for(endpoint))>1:issues.append(ref+':'+p+': explicit no-connect is connected')
    issues.extend(graph.diagnostics)
    if graph.invalid_endpoints:issues.append('Invalid physical wire endpoints')
    corrections=[]
    original=link.ir.original_snapshot
    for ref,c in link.ir.components.items():
        current=c.model_dump(mode='json');before=original.get('components',{}).get(ref,{})
        for field in ('kind','value_text','normalized_value','normalized_unit','pins'):
            if current[field]!=before.get(field):corrections.append(ref+': reviewed '+field)
    if [n.model_dump(mode='json') for n in link.ir.nets]!=original.get('nets',[]):corrections.append('Reviewed source nets differ from initial extraction')
    return {'connectivity_match':not missing and not unexpected and not issues,'missing_nets':missing,'unexpected_nets':unexpected,'issues':issues,
            'physical_packages_resolved':all(c.package_choice for c in link.ir.components.values()) and
                (not project.assembly or not project.assembly.board or
                 (project.assembly.board.reviewed and not project.assembly.warnings)),'warnings':link.warnings,
            'comparison_basis':'SOURCE-REVIEWED CONNECTIVITY; not independently verified' if link.ir.source.recognition=='manual_assisted' else 'Reviewed IR; embedded original and initial extraction preserved',
            'independently_verified':False,'unresolved_visual_items':link.ir.visual_review.unresolved_count() if link.ir.visual_review else 0,
            'review_modified_source':bool(corrections),'source_review_changes':corrections,
            'switch_states':'Compared external wiring; source switch contact states only when explicitly supplied; no device simulation'}
