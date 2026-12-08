"""Ideal conductive connectivity for physical wires and switch contacts."""

from collections import deque
from dataclasses import dataclass, field

from .model import Project, Terminal

Pin = tuple[str, str]


def pin(terminal: Terminal) -> Pin:
    return (terminal.component_id, terminal.terminal_id) if terminal else None


@dataclass
class Connectivity:
    nets: list[tuple[Pin, ...]]
    unwired: tuple[Pin, ...]
    invalid_endpoints: list[tuple[str, str, Pin]]
    switch_contacts: list[tuple[Pin, Pin]]
    diagnostics: list[str] = field(default_factory=list)

    def net_for(self, terminal: Pin) -> tuple[Pin, ...]:
        return next((net for net in self.nets if terminal in net), ())

    def direct_shorts(self, expected_isolated: list[tuple[Pin, Pin]]) -> list[tuple[Pin, Pin]]:
        """Report conductive bridges only for explicitly specified isolation pairs."""
        return [(first, second) for first, second in expected_isolated
                if first != second and second in self.net_for(first)]


def analyze(project: Project) -> Connectivity:
    graph: dict[Pin, set[Pin]] = {}
    contacts = []
    wired = set()
    invalid = []
    diagnostics = []

    def connect(first: Pin, second: Pin) -> None:
        graph[first].add(second)
        graph[second].add(first)

    for part in project.components.values():
        definition = project.definitions.get(part.definition_id)
        if definition is None:
            diagnostics.append(f'Missing definition for {part.id}')
            continue
        graph.update({(part.id, name): set() for name in definition.terminals})
        if definition.states:
            position=part.properties.get('position')
            if type(position) is not int or not 1<=position<=len(definition.states):
                diagnostics.append(f'Invalid contact state for {part.id}')
                continue
            state = definition.states[position-1]
            for first, second in state:
                pair = ((part.id, first), (part.id, second))
                if pair[0] not in graph or pair[1] not in graph:
                    diagnostics.append(f'Invalid contact terminal on {part.id}')
                    continue
                connect(*pair)
                contacts.append(pair)
        if definition.engineering and definition.engineering.pickup:
            for first,second in definition.engineering.pickup.internal_connections:
                a,b=(part.id,first),(part.id,second)
                if a in graph and b in graph:connect(a,b)
                else:diagnostics.append(f'Invalid internal pickup link on {part.id}')

    for part in project.components.values():
        for terminal_id,lead in part.passive_leads.items():
            if not lead.attachment:continue
            first,second=(part.id,terminal_id),pin(lead.attachment)
            if first in graph and second in graph:connect(first,second);wired.update((first,second))
            else:invalid.append((part.id,'passive_lead',second))

    for wire in project.wires.values():
        first, second = pin(wire.source), pin(wire.destination)
        for end, endpoint in (("source", first), ("destination", second)):
            if endpoint is None:continue  # An explicit open end is not an invalid or conductive terminal.
            if endpoint not in graph:
                invalid.append((wire.id, end, endpoint))
            else:
                wired.add(endpoint)
        if first in graph and second in graph:
            connect(first, second)

    # Names only connect terminals when explicitly assigned, within the same ground domain.
    groups = {}
    for net in project.named_nets.values():
        valid=[]
        for terminal in net.terminals:
            endpoint=pin(terminal)
            if endpoint in graph:valid.append(endpoint)
            else:invalid.append((net.id,'named_net',endpoint))
        groups.setdefault((net.domain, net.scope, net.name), []).extend(valid)
    for terminals in groups.values():
        for first, second in zip(terminals, terminals[1:]):
            if first in graph and second in graph:
                connect(first, second)

    remaining = set(graph)
    nets = []
    for start in sorted(graph):
        if start not in remaining:
            continue
        remaining.remove(start)
        queue = deque([start])
        net = []
        while queue:
            current = queue.popleft()
            net.append(current)
            for neighbor in graph[current] & remaining:
                remaining.remove(neighbor)
                queue.append(neighbor)
        nets.append(tuple(sorted(net)))
    return Connectivity(nets, tuple(sorted(graph.keys() - wired)), invalid, contacts, diagnostics)


@dataclass(frozen=True)
class ElementConnection:
    kind: str
    source: Pin
    destination: Pin
    value_si: float | None = None


def element_connections(project):
    """Non-ideal element paths for inspection; never collapse them into conductive nets."""
    result=[]
    for part in project.components.values():
        definition=project.definitions[part.definition_id]
        if definition.engineering and definition.engineering.pickup:
            for coil in definition.engineering.pickup.coils:
                if coil.start and coil.finish:
                    result.append(ElementConnection('pickup_coil',(part.id,coil.start),(part.id,coil.finish)))
        elif (definition.shape in ('resistor','cap') or definition.shape=='module' and part.properties.get('source_kind') in ('resistor','capacitor','polarized_capacitor')) and len(definition.terminals)==2:
            first,second=definition.terminals
            kind='resistive' if definition.shape=='resistor' or part.properties.get('source_kind')=='resistor' else 'capacitive'
            value=part.properties.get('resistance_ohms' if kind=='resistive' else 'capacitance_farads')
            result.append(ElementConnection(kind,(part.id,first),(part.id,second),value))
        if definition.shape=='pot':
            groups=definition.engineering.properties.get('sections') if definition.engineering else None
            sections=groups.value if groups else ([['lug_1','wiper','lug_3']] if 'wiper' in definition.terminals else [['1','2','3']] if '2' in definition.terminals else [])
            for index,section in enumerate(sections):
                if len(section)!=3: continue
                outer,wiper,last=section
                result.append(ElementConnection('resistive',(part.id,outer),(part.id,last),part.properties.get('resistance_ohms' if index==0 else 'gang_b_resistance_ohms')))
                if not (part.properties.get('no_load') and part.properties.get('at_no_load_stop')):
                    result.append(ElementConnection('resistive_wiper',(part.id,outer),(part.id,wiper)))
        if definition.states:
            for a,b in definition.states[int(part.properties['position'])-1]:
                result.append(ElementConnection('switch_controlled',(part.id,a),(part.id,b),0))
    for part in project.components.values():
        for terminal_id,lead in part.passive_leads.items():
            if lead.attachment:result.append(ElementConnection("conductive_lead",(part.id,terminal_id),pin(lead.attachment),0))
    shield_ids={c.shield_wire_id for c in project.cables.values() if c.shield_wire_id}
    for wire in project.wires.values():
        if wire.source is None or wire.destination is None:continue
        result.append(ElementConnection('shield' if wire.electrical_function=='shield' or wire.id in shield_ids else 'direct',pin(wire.source),pin(wire.destination),0))
    return result
