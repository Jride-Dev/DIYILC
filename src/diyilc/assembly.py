"""Isolated-pad assembly for small, passive, low-level audio networks."""
from collections import deque
from dataclasses import dataclass
from .electrical import pin
from math import dist
from .model import PhysicalPackage
from .schematic_layout import compare_source, generate_project

PITCH = 2.54
SIZE = 11
BOTTOM = -1.6
JOINT = -2.0
LANE = -3.5
MAPPING = {'1': 'a', '2': 'b'}
WARNING = 'Keep disconnected. Check actual sizes, ratings and joints independently. Construction has not been reviewed.'


def eligibility(ir, library):
    if ir.source.recognition != 'structured' or ir.issues or ir.visual_review:
        raise ValueError('Review the original drawing first. Image traces and unresolved imports cannot produce instructions.')
    if not 2 <= len(ir.components) <= 3:
        raise ValueError('This board supports two or three axial resistors only.')
    choices = {}
    for ref, c in ir.components.items():
        key = f'res-{int(c.normalized_value or 0)}'
        if (c.kind != 'resistor' or c.symbol not in ('Device:R', 'Device:R_US')
                or c.contact_states or any(p.electrical_type not in ('passive','unspecified') for p in c.pins.values())
                or set(c.pins) != set(MAPPING) or c.normalized_unit != 'Ω'
                or any(p.no_connect for p in c.pins.values()) or c.confidence < 1
                or key not in library or library[key].properties.get('resistance_ohms') != c.normalized_value
                or library[key].shape != 'resistor' or library[key].dimensions != (9,4,4)
                or any(value for field, value in c.properties.items() if field != 'datasheet')):
            raise ValueError(f'{ref} needs a different package or pin review. Use Expert mode to inspect the part.')
        choices[ref] = key
    if (len(ir.nets) != len(choices) or any(len(n.pins) != 2 or n.aliases
            or n.domain not in ('signal','signal_ground')
            or n.name.upper() not in ('IN', 'OUT', 'GND', 'INPUT', 'OUTPUT', 'RETURN', 'SIGNAL')
            or n.pins[0].reference == n.pins[1].reference for n in ir.nets)
            or len({n.name for n in ir.nets}) != len(ir.nets)):
        raise ValueError('Only explicit pairs of low-level signal and return connections are supported. No power or amplifier wiring.')
    return choices


def hole(point):
    x, y, z = point
    cell = round(x/PITCH), round(y/PITCH)
    if not inside(cell) or dist(point, xyz(cell, JOINT)) > .0001:
        raise ValueError('A lead misses its hole. Move the body onto the board grid or undo the edit.')
    return cell


def inside(cell):
    return all(0 <= axis < SIZE for axis in cell)


def xyz(cell, z):
    return cell[0]*PITCH, cell[1]*PITCH, z


def address(cell):
    return chr(65 + cell[1]) + str(cell[0]+1)


def route(start, end, reserved):
    """Shortest orthogonal unused corridor on the solder side, no shared pads."""
    queue = deque([[start]])
    seen = {start}
    while queue:
        path = queue.popleft()
        x, y = path[-1]
        for cell in ((x,y+1), (x,y-1), (x+1,y), (x-1,y)):
            if cell == end:
                return path + [end]
            if inside(cell) and cell not in seen and cell not in reserved:
                seen.add(cell)
                queue.append(path + [cell])
    raise ValueError('No free jumper path. Move a resistor to make room.')


def bends(path):
    return [cell for i, cell in enumerate(path) if i in (0, len(path)-1)
            or (path[i-1][0] != path[i+1][0] and path[i-1][1] != path[i+1][1])]


def footprint(span):
    if span not in (6, 8):
        raise ValueError('Choose a supported lead spacing.')
    return PhysicalPackage(id=f'perf.axial.{span}', dimensions=(9,4,4),
        terminals={'a': (-span*PITCH/2,0,JOINT), 'b': (span*PITCH/2,0,JOINT)},
        mechanical={'terminal_width_mm': 1.4, 'terminal_depth_mm': 1.4, 'terminal_height_mm': .8},
        orientation='Horizontal axial, nonpolar. Form leads down through isolated holes.')


def create(ir, library, span):
    ir = ir.model_copy(deep=True)
    for ref, key in eligibility(ir, library).items():
        c = ir.components[ref]
        c.package_choice = key
        c.pin_map = MAPPING.copy()
    project = generate_project(ir, library, acknowledged=True)
    from .model import Assembly
    project.assembly = Assembly(span=span, warnings=[WARNING])
    # Reserve a corridor on each side for return wiring.
    package = footprint(span)
    row_pitch = int(package.dimensions[1] / PITCH) + 2
    mid = (SIZE-1)//2
    for i, part in enumerate(project.components.values()):
        project.set_package(part.id, package)
        part.place(mid*PITCH, (mid + (i-1)*row_pitch)*PITCH, 0)
    for w in project.wires.values():
        w.color = '#253651' if w.electrical_function == 'ground' else '#e37632'
        w.stripped_start_mm = w.stripped_end_mm = 1.5
    return regenerate(project)


@dataclass(frozen=True)
class Step:
    title: str
    text: str
    owner: str = ''
    underside: bool = False

    @property
    def key(self):
        return self.title + ' ' + self.text


def check_source(project):
    link = project.imported_schematic
    if not link or not project.assembly:
        raise ValueError('Start with a supported schematic to create a board.')
    report = compare_source(project)
    if (not report['connectivity_match'] or report['review_modified_source']
            or any('High-voltage' in s for s in link.warnings)
            or link.ir.issues or link.ir.source.recognition != 'structured'
            or project.cables or len(project.components) != len(link.component_ids)
            or len(project.wires) != len(link.ir.nets)):
        raise ValueError('The layout differs from the source. Compare the wiring and values in Expert mode.')
    choices = eligibility(link.ir, {d.definition_id:d for d in project.definitions.values()})
    for ref, key in choices.items():
        part = project.components[link.component_ids[ref]]
        if (link.pin_maps.get(ref) != MAPPING or link.ir.components[ref].package_choice != key
                or project.definitions[part.definition_id].definition_id != key
                or part.passive_leads or project.visual_model(part)
                or part.package_override != footprint(project.assembly.span)):
            raise ValueError(ref + ' has a different package or terminal mapping. Check the part before continuing.')


def plan(project, reroute=False):
    if project.assembly and project.assembly.board:
        from .board import guide
        return guide(project)
    check_source(project)
    steps = [Step('Prepare the board', 'Use 11 × 11 separate pads, 2.54 mm pitch, 1 mm holes and 1.6 mm thickness. Mark A1 at bottom left on the component face. Columns run right, rows A–K run up. Check isolation.')]
    occupied = set()
    locations = {}
    envelopes = []
    for ref, cid in sorted(project.imported_schematic.component_ids.items()):
        part = project.components[cid]
        x, y, z = part.position
        roll, tilt, angle = part.orientation
        if roll or tilt or z or angle % 90:
            raise ValueError(ref + ' must lie flat at a right angle to the grid.')
        a, b = [hole(part.transform(p)) for p in part.package_override.terminals.values()]
        # Reserve the entire formed span plus body clearance, including both bends.
        w, h = project.assembly.span*PITCH/2 + .5, 2.5
        if angle % 180:
            w, h = h, w
        if (min(x-w, y-h) < -PITCH/2 or max(x+w, y+h) > (SIZE-.5)*PITCH
                or any(abs(x-X) < w+W and abs(y-Y) < h+H for X,Y,W,H in envelopes)):
            raise ValueError(ref + ' overlaps another part or the board edge.')
        envelopes.append((x,y,w,h))
        occupied.update((a,b))
        locations[cid] = f'{ref} · {part.properties["source_value"]}'
        steps.append(Step('Fit ' + locations[cid], f'Form the leads {dist(a,b)*PITCH:.2f} mm apart. Insert a at {address(a)} and b at {address(b)} from above. Nonpolar, {angle%360:g}°. Tack both pads underneath. Keep the two pads separate.', cid))
    link = project.imported_schematic
    for net in link.ir.nets:
        ids = link.generated_wires.get(net.id, [])
        if len(ids) != 1 or ids[0] not in project.wires:
            raise ValueError('A planned wire is missing. Inspect the original connections.')
        w = project.wires[ids[0]]
        expected = {(link.component_ids[t.reference], MAPPING[t.pin]) for t in net.pins}
        if {pin(w.source),pin(w.destination)} != expected or w.label != net.name:
            raise ValueError('A jumper differs from the original connection.')
        if (not w.source or not w.destination or w.routing_reference_component or w.routing_segments
                or w.insulation_mm > 1.4 or w.conductor_mm > .65 or w.minimum_bend_radius_mm
                or w.stripped_start_mm != 1.5 or w.stripped_end_mm != 1.5):
            raise ValueError('This jumper needs manual routing review.')
        start, end = [hole(project.endpoint(t)) for t in (w.source,w.destination)]
        path = route(start, end, occupied)
        occupied.update(path)
        corners = bends(path)
        controls = [xyz(cell, LANE) for cell in corners]
        if reroute:
            w.controls = controls
        if w.controls != controls:
            raise ValueError('A jumper no longer follows its planned path. Preview new routes before continuing.')
        def label(t, cell):
            return f'{locations[t.component_id]} / {t.terminal_id} at {address(cell)}'
        endpoints = label(w.source,start) + ' to ' + label(w.destination,end)
        via = ' → '.join(map(address,corners))
        steps.append(Step('Solder jumper · ' + w.label, f'{endpoints}. On the underside, follow {via} with insulated {w.awg} AWG wire. Solder only the stripped ends to those pads. Coordinates stay fixed when flipped.', w.id, True))
        steps.append(Step('Check ' + w.label, f'With power disconnected, check continuity from {endpoints}. Inspect {via} and nearby pads for solder bridges.', w.id, True))
    return steps


def regenerate(project):
    if project.assembly and project.assembly.board:
        from .board import reroute
        return reroute(project)
    candidate = project.model_copy(deep=True)
    steps = plan(candidate, True)
    state = candidate.assembly
    state.instructions = [s.key for s in steps]
    state.completed = [s.key for s in steps if s.key in state.completed]
    state.index = min(state.index, len(steps)-1)
    return candidate
