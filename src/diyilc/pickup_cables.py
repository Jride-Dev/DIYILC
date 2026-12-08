"""Pickup-end assignment is evidence-scoped; free ends are never synthetic terminals."""
from .model import CableDefinition,Wire,Terminal

def load_demo(scheme):
    from importlib.resources import files
    from .model import Project
    if scheme not in ('series','split','parallel'):raise ValueError('Unknown pickup cable example')
    return Project.model_validate_json(files('diyilc').joinpath('assets/examples/phase841_'+scheme+'.diyilc').read_bytes())

def pickup_pins(definition):
    pickup=definition.engineering.pickup if definition.engineering else None
    if pickup and not pickup.active and len(pickup.coils)==2:
        pins=[p for coil in pickup.coils for p in (coil.start,coil.finish)]
        if len(set(pins))==4 and all(p in definition.terminals for p in pins):return pins
    for pins in (['a_start','a_finish','b_start','b_finish'],['coil_a_start','coil_a_finish','coil_b_start','coil_b_finish']):
        if definition.shape=='pickup' and all(p in definition.terminals for p in pins):return pins
    return []

def create_pickup_cable(project,component_id):
    part=project.components[component_id];definition=project.definition_for(part);pins=pickup_pins(definition)
    if not pins:raise ValueError('This pickup does not expose a compatible four-conductor cable')
    shield='shield' if 'shield' in definition.terminals else None
    members=pins+([shield] if shield else [])
    local=tuple(sum(definition.terminals[p][i] for p in pins)/4 for i in range(3));start=part.transform(local);end=(start[0]+45,start[1]+35,start[2]+3)
    wires=[];statuses={};expected={};labels={}
    pickup=definition.engineering.pickup if definition.engineering else None
    for i,pin in enumerate(members):
        conductor=next((c for c in pickup.conductors if c.terminal_id==pin),None) if pickup else None
        evidence=definition.engineering.properties.get(conductor.evidence_property) if conductor and conductor.evidence_property else None
        verified=bool(evidence and evidence.status=='VERIFIED_MANUFACTURER' and isinstance(evidence.value,dict) and evidence.value.get(pin)==conductor.color_name)
        role='shield' if pin==shield else 'signal';color=(conductor.color_hex if verified else None) or ('#b8c2c6' if role=='shield' else ('#df6060','#dfb557','#69a2d1','#a882cd')[i])
        name=conductor.color_name+' / '+pin if verified else ('Shield' if role=='shield' else 'Core '+str(i+1))+' / unverified color and assignment'
        wire=Wire(source=Terminal(component_id=part.id,terminal_id=pin) if verified else None,source_free=part.transform(definition.terminals[pin]),destination_free=(end[0]+15+(i%2)*4,end[1]+(i-2)*5,end[2]),color=color,label=name,awg=24,insulation_mm=.55 if role=='shield' else 1.2,custom_conductor_mm=.5 if role=='shield' else None,insulation_material='none' if role=='shield' else 'PVC',material='tinned copper',construction='stranded',stripped_end_mm=3,electrical_function=role,insulation_source='Generic editable physical cable dimensions; only named conductor color/terminal mapping is manufacturer verified')
        project.wires[wire.id]=wire;wires.append(wire);statuses[wire.id]='verified' if verified else 'unresolved';labels[wire.id]=name
        if verified:expected[wire.id]=pin
    template=CableDefinition(id='cable.pickup.generic.4c'+('.shield' if shield else ''),name='Pickup cable / generic physical construction',kind='four_conductor_pickup',conductor_count=4,shielded=bool(shield),jacket_diameter_mm=5)
    cable=project.create_cable(template,[w.id for w in wires[:4]],wires[-1].id if shield else None)
    cable.name=part.name+' cable';cable.jacket_start=start;cable.jacket_end=end;cable.pickup_component_id=part.id;cable.pickup_exit_local=local;cable.pickup_terminal_map=expected;cable.mapping_status=statuses;cable.conductor_labels=labels
    project.check_references();return cable

def cable_warnings(project,cable):
    from .electrical import analyze
    from .validation import pickup_topology
    warnings=[];net=analyze(project)
    for wire_id in cable.conductors.values():
        wire=project.wires[wire_id];name=cable.conductor_labels.get(wire_id,wire.label or wire_id)
        if wire.source is None:warnings.append(name+': source assignment unresolved')
        if wire.destination is None:warnings.append(name+(': shield unconnected' if wire_id==cable.shield_wire_id else ': destination unconnected (open, not a short)'))
        expected=cable.pickup_terminal_map.get(wire_id)
        if expected and wire.source!=Terminal(component_id=cable.pickup_component_id,terminal_id=expected):warnings.append(name+': source differs from documented assignment')
        if wire.destination:
            try:project.endpoint(wire.destination)
            except KeyError:warnings.append(name+': invalid destination terminal')
    if cable.pickup_component_id in project.components:
        topology=pickup_topology(project,cable.pickup_component_id)['topology']
        if topology=='both_coils_bypassed':warnings.append('Both pickup coils are shorted/bypassed; review intended wiring')
        expected={'series':'series','parallel':'parallel'}
        if cable.wiring_intent in expected and topology!=expected[cable.wiring_intent]:warnings.append('Expected '+cable.wiring_intent+' links are missing; observed '+topology)
        if cable.wiring_intent=='split' and topology not in ('series','coil_a_bypassed','coil_b_bypassed'):warnings.append('Split intent: no series link or bypassed-coil state detected')
        if cable.wiring_intent in ('series','split','parallel') and all(project.wires[w].destination for w in cable.conductor_wire_ids):
            returns=[project.wires[w].destination for w in cable.conductor_wire_ids if project.wires[w].source and project.wires[w].source.terminal_id in ('coil_b_start','b_start')]
            for terminal in returns:
                members=net.net_for((terminal.component_id,terminal.terminal_id))
                if not any(pin in ('case_ground','sleeve','ground') for _,pin in members):warnings.append('Return path does not reach a named ground/sleeve terminal; confirm intended configuration')
    return warnings
