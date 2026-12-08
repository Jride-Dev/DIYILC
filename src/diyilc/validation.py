"""Separate structural validation, ideal-net tracing and limited pickup topology analysis."""
from collections import deque
from dataclasses import asdict
from pydantic import ValidationError
from .model import Project,Terminal
from .electrical import analyze,pin,element_connections


def structural_validation(project):
    try:
        Project.model_validate(project.model_dump())
        return {'valid':True,'errors':[]}
    except ValidationError as error:
        return {'valid':False,'errors':[{'location':'.'.join(map(str,item['loc'])),'message':item['msg']} for item in error.errors()]}
    except (KeyError,ValueError,TypeError) as error:
        return {'valid':False,'errors':[{'location':'project','message':str(error)}]}


def pickup_topology(project,component_id,output=None):
    part=project.components[component_id];definition=project.definitions.get(part.definition_id)
    if not definition or not definition.engineering or not definition.engineering.pickup:
        return {'component_id':component_id,'topology':'unsupported','reason':'No explicit coil engineering record'}
    pickup=definition.engineering.pickup
    if pickup.active or any(not c.start or not c.finish for c in pickup.coils):
        return {'component_id':component_id,'topology':'unsupported','reason':'Internal/active coil ends are not exposed or documented'}
    if len(pickup.coils)!=2:
        return {'component_id':component_id,'topology':'single_coil' if len(pickup.coils)==1 else 'unsupported',
                'reason':'No two-coil topology inferred from appearance'}
    connectivity=analyze(project)
    def root(terminal):return connectivity.net_for((component_id,terminal))
    a,b=pickup.coils
    a1,a2,b1,b2=map(root,(a.start,a.finish,b.start,b.finish))
    if not all((a1,a2,b1,b2)):
        return {'component_id':component_id,'topology':'unsupported','reason':'Invalid coil terminal reference'}
    short_a=a1==a2;short_b=b1==b2
    if short_a and short_b:kind='both_coils_bypassed'
    elif short_a:kind='coil_a_bypassed'
    elif short_b:kind='coil_b_bypassed'
    elif {a1,a2}=={b1,b2}:kind='parallel'
    elif len({a1,a2}&{b1,b2})==1:kind='series'
    else:kind='independent'
    output_result='Not evaluated: no output pair supplied'
    if output:
        hot=connectivity.net_for(pin(output[0]));cold=connectivity.net_for(pin(output[1]))
        if hot and cold and hot!=cold:
            across={hot,cold}
            across_a={a1,a2}==across and not short_a
            across_b={b1,b2}==across and not short_b
            if across_a and across_b:output_result='Both coils across supplied output pair'
            elif across_a:output_result='Coil A across supplied output; coil B is bypassed or not a complete output branch'
            elif across_b:output_result='Coil B across supplied output; coil A is bypassed or not a complete output branch'
            elif kind=='series' and {a1,a2,b1,b2}-{next(iter({a1,a2}&{b1,b2}))}==across:
                output_result='Series chain spans supplied output pair'
            else:output_result='Open or unsupported path to supplied output pair'
        else:output_result='Invalid, open or shorted supplied output pair'
    return {'component_id':component_id,'topology':kind,'output_check':output_result,
            'scope':'Conductive topology only; phase, magnetic hum cancellation, output and frequency response are not established'}


def trace_terminals(project,start,finish):
    connectivity=analyze(project)
    start,end=pin(start),pin(finish)
    vertices={terminal for net in connectivity.nets for terminal in net}
    if start not in vertices or end not in vertices:return {'connected':False,'path':[],'reason':'Invalid terminal reference'}
    graph={terminal:set() for terminal in vertices}
    edges=list(connectivity.switch_contacts)
    edges.extend(((part.id,terminal_id),pin(lead.attachment)) for part in project.components.values() for terminal_id,lead in part.passive_leads.items() if lead.attachment)
    edges.extend((pin(w.source),pin(w.destination)) for w in project.wires.values())
    groups={}
    for net in project.named_nets.values():groups.setdefault((net.domain,net.scope,net.name),[]).extend(pin(t) for t in net.terminals)
    for members in groups.values():edges.extend(zip(members,members[1:]))
    for part in project.components.values():
        definition=project.definitions.get(part.definition_id)
        if definition and definition.engineering and definition.engineering.pickup:
            edges.extend(((part.id,a),(part.id,b)) for a,b in definition.engineering.pickup.internal_connections)
    for a,b in edges:
        if a in graph and b in graph:graph[a].add(b);graph[b].add(a)
    queue=deque([start]);previous={start:None}
    while queue:
        current=queue.popleft()
        if current==end:break
        for neighbor in sorted(graph[current]):
            if neighbor not in previous:previous[neighbor]=current;queue.append(neighbor)
    if end not in previous:return {'connected':False,'path':[],'reason':'No direct conductive path; passive elements are not ideal wires'}
    route=[];current=end
    while current is not None:route.append(current);current=previous[current]
    return {'connected':True,'path':list(reversed(route)),'reason':'Direct wires, explicit ground aliases and selected/internal contacts only'}


def electrical_validation(project):
    from .pickup_cables import cable_warnings
    structural=structural_validation(project);connectivity=analyze(project)
    topologies=[]
    for part in project.components.values():
        d=project.definitions.get(part.definition_id)
        if d and d.engineering and d.engineering.pickup:topologies.append(pickup_topology(project,part.id))
    elements=[]
    if structural['valid']:
        for edge in element_connections(project):
            row=asdict(edge);row['component_type']=project.definitions[project.components[edge.source[0]].definition_id].type_id
            elements.append(row)
    return {'pickup_cable_warnings':{c.id:cable_warnings(project,c) for c in project.cables.values() if c.pickup_component_id},'placement_warnings':project.placement_warnings() if structural['valid'] else [],'structural':structural,'behavior_analysis':{'scope':'Ideal connectivity and documented exposed coil topology only',
        'whole_layout_correctness':'NOT ESTABLISHED','pickup_topologies':topologies,
        'unsupported':['Analog response/output level','Magnetic/electrical phase and hum cancellation without specific evidence','Undocumented active/internal pickup circuitry','External plug and amplifier/load behavior'],
        'elements':elements},'invalid_references':connectivity.invalid_endpoints,'diagnostics':connectivity.diagnostics,
        'unconnected_terminals':[net[0] for net in connectivity.nets if len(net)==1], 'conductive_nets':connectivity.nets,
        'explicit_named_nets':[{'id':n.id,'domain':n.domain,'name':n.name,'terminals':[pin(t) for t in n.terminals]} for n in project.named_nets.values()]}
