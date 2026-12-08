"""Shared vector artwork and display-independent SVG export."""

from math import floor, log10, cos, sin, tau
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

from .model import Component, Definition, Project, Terminal


GROUND_SEGMENTS = ((0, -5, 0, 0), (-5, 0, 5, 0), (-3, 2, 3, 2), (-1, 4, 1, 4))


DIGIT_COLORS = ("#282828", "#694222", "#bd222b", "#e57930", "#eaca45",
                "#42894b", "#346eb1", "#81559d", "#84878c", "#ededed")
TOLERANCE_COLORS = {0.1: "#81559d", 0.05: "#84878c", 0.25: "#346eb1", 0.5: "#42894b", 1: "#694222", 2: "#bd222b", 5: "#c6a454", 10: "#aaaeb9"}


def resistor_bands(part: Component) -> tuple[str, ...]:
    value = float(part.properties["resistance_ohms"])
    tolerance = TOLERANCE_COLORS.get(part.properties.get("tolerance_percent", 5))
    count = int(part.properties.get("band_count", 4))
    if count not in (4, 5, 6) or value <= 0 or tolerance is None:
        return ()
    significant = 2 if count == 4 else 3
    exponent = floor(log10(value)) - significant + 1
    if not -2 <= exponent <= 9:
        return ()
    digits = value / 10 ** exponent
    rounded = round(digits)
    if not 10**(significant-1) <= rounded < 10**significant or abs(digits-rounded) > 1e-7:
        return ()  # Do not print an incorrect rounded value on a custom resistor.
    multiplier = {-2: "#aaaeb9", -1: "#c6a454"}.get(exponent)
    if multiplier is None: multiplier = DIGIT_COLORS[exponent]
    bands = tuple(DIGIT_COLORS[int(digit)] for digit in str(rounded)) + (multiplier, tolerance)
    if count == 6:
        tcr = {1:8, 5:7, 10:6, 15:3, 25:4, 50:2, 100:1, 250:0}.get(part.properties.get("temperature_coefficient_ppm"))
        if tcr is None: return ()
        bands += (DIGIT_COLORS[tcr],)
    return bands


def outlines(definition: Definition, part: Component):
    if definition.variant == "ground-symbol":
        return
    width, depth, _ = definition.dimensions
    shape = definition.shape
    pickup = definition.engineering.pickup if definition.engineering else None
    if shape == "pickup" and pickup and pickup.physical_parts:
        for physical in pickup.physical_parts:
            x,y,_=physical.position;w,d,_=physical.dimensions
            yield "ellipse" if physical.primitive=="cylinder" else "rect",x-w/2,y-d/2,w,d,physical.color
    elif shape == "pickup" and pickup and pickup.construction == "precision_split_coil":
        yield "rect", -width/2, -depth/2, width/2, depth*.55, definition.color
        yield "rect", 0, -depth*.05, width/2, depth*.55, definition.color
    else:
        yield ("ellipse" if shape in ("pot", "resistor", "junction") or definition.variant in ("ceramic", "electrolytic") else "rect",
           -width / 2, -depth / 2, width, depth, definition.color)
    if shape == "resistor":
        bands = () if part.properties.get("resistor_type") == "smd" else resistor_bands(part)
        for index, color in enumerate(bands):
            yield "rect", width * (-.35 + index*.7/max(1,len(bands)-1)), -depth*.4, width*.045, depth*.8, color
    mechanical = definition.physical_package.mechanical if definition.physical_package else {}
    if shape == "jack" and definition.variant == "pcb_enclosed_trs":
        yield "rect",width/2,-5.7,3.74,11.4,"#b7c3cc"
    elif shape in ("pot", "jack"):
        shaft = mechanical.get("shaft_diameter_mm", 8)
        yield "ellipse", -shaft/2, -shaft/2, shaft, shaft, "#b7c3cc"
    if shape == "pot" and (mechanical.get("shaft_type") == "split" or definition.variant.endswith("-split")):
        yield "rect", -0.45, -3.5, 0.9, 7, "#40515d"
    if shape == "pickup" and definition.variant in ("p90-dogear", "jazz-bass", "precision-bass"):
        for x in (-width / 2 - 4, width / 2 - 2):
            yield "rect", x, -3, 6, 6, definition.color
    if shape == "switch":
        yield "rect", -3, -2, 6, 4, "#b7c3cc"
    if shape == "cap" and part.properties.get("polarity") == "polarized":
        yield "rect", width*.25, -depth*.45, width*.12, depth*.9, "#d6dde0"
        # Plus near the positive terminal; stripe near negative side.
        yield "rect", -width*.35, -1.4, .6, 2.8, "#ffffff"
        yield "rect", -width*.35-1.1, -.3, 2.8, .6, "#ffffff"
    if shape == "pickup" and pickup:
        for point in pickup.mounting_points:
            if not pickup.physical_parts:yield "rect", point[0]-3, point[1]-3, 6, 6, "#a7b1ba"
            yield "ellipse", point[0]-1, point[1]-1, 2, 2, "#151c25"
        for pole in pickup.poles:
            if pole.style in ("covered", "concealed"): continue
            x,y,_ = pole.position
            w,d,_ = pole.dimensions
            kind = "rect" if pole.style == "blade" else "hex" if pole.style == "hex_screw" else "ellipse"
            yield kind, x-w/2, y-d/2, w, d, "#b7c3cc"
            if pole.style == "slotted_screw":
                yield "rect", x-w*.35, y-.25, w*.7, .5, "#303944"
            if pole.style == "hex_screw":
                yield "hex", x-w*.25, y-d*.25, w*.5, d*.5, "#303944"
    elif shape == "pickup" and definition.variant != "covered":
        rows = (-depth / 4, depth / 4) if definition.properties["coil_count"] == 2 else (0,)
        for y in rows:
            for index in range(6):
                yield "ellipse", (index - 2.5) * width / 8 - 1.4, y - 1.4, 2.8, 2.8, "#b7c3cc"


def value_text(part: Component) -> str:
    if "resistance_ohms" in part.properties:
        value = float(part.properties["resistance_ohms"])
        return f"{value / 1000:g} kΩ" if value >= 1000 else f"{value:g} Ω"
    if "capacitance_farads" in part.properties:
        return f"{float(part.properties['capacitance_farads']) * 1e9:g} nF"
    if "position" in part.properties:
        return f"Position {part.properties['position']}"
    return ""


def svg(project: Project, path: Path) -> None:
    bounds = [(x, y) for wire in project.wires.values() for x, y, _ in project.wire_path(wire)]
    bounds.extend((x,y) for part in project.components.values() for pin in part.passive_leads for x,y,_ in project.passive_lead_path(part,pin))
    for part in project.components.values():
        definition = project.definition_for(part)
        x, y, _ = part.position
        margin = max(*definition.dimensions[:2], len(part.name) * 2)
        bounds.extend(((x - margin, y - margin), (x + margin, y + margin)))
    xs, ys = zip(*(bounds or [(0, 0), (100, 100)]))
    x, y = min(xs) - 10, min(ys) - 10
    width, height = max(xs) - x + 10, max(ys) - y + 10
    root = Element("svg", xmlns="http://www.w3.org/2000/svg",
                   viewBox=f"{x} {y} {width} {height}", width=f"{width}mm", height=f"{height}mm")
    SubElement(root, "rect", x=str(x), y=str(y), width=str(width), height=str(height), fill="#151c25")
    from .wire_geometry import render_strokes as strokes
    for wire in project.wires.values():
        for path_points, diameter, color in strokes(project.wire_path(wire),wire):
            points = " ".join(f"{x},{y}" for x,y,_ in path_points)
            SubElement(root,"polyline",points=points,fill="none",stroke=color,
                       attrib={"stroke-width":str(diameter),"stroke-linejoin":"round","stroke-linecap":"round",
                               "data-wire-id":wire.id,"data-diagram-style":wire.diagram_style,"data-stripe-type":wire.stripe_type})
    for part in project.components.values():
        for pin,lead in part.passive_leads.items():
            points=' '.join(f'{x},{y}' for x,y,_ in project.passive_lead_path(part,pin))
            SubElement(root,'polyline',points=points,fill='none',stroke=lead.color,attrib={'stroke-width':str(lead.diameter_mm),'data-passive-lead':part.id+':'+pin})
    for wire in project.wires.values():
        if wire.label_visible and wire.label:
            from .wire_geometry import point_at, length
            route=project.wire_path(wire);px,py,_=point_at(route,length(route)/2)
            SubElement(root,"text",x=str(px),y=str(py-2),fill=wire.color,attrib={"font-size":"3"}).text=wire.label
    for part in project.components.values():
        x, y, _ = part.position
        definition = project.definition_for(part)
        group = SubElement(root, "g", transform=f"translate({x} {y}) rotate({part.orientation[2]})")
        if definition.variant == "ground-symbol":
            for x1, y1, x2, y2 in GROUND_SEGMENTS:
                SubElement(group, "line", x1=str(x1), y1=str(y1), x2=str(x2), y2=str(y2),
                           stroke="#b4bdc5", attrib={"stroke-width": "0.8"})
        for kind, left, top, w, h, fill in outlines(definition, part):
            if kind == "ellipse":
                SubElement(group, kind, cx=str(left+w/2), cy=str(top+h/2),
                           rx=str(w/2), ry=str(h/2), fill=fill)
            elif kind == "hex":
                points = " ".join(f"{left+w/2+cos(i*tau/6)*w/2},{top+h/2+sin(i*tau/6)*h/2}" for i in range(6))
                SubElement(group,"polygon",points=points,fill=fill)
            else:
                SubElement(group, kind, x=str(left), y=str(top), width=str(w), height=str(h), fill=fill)
        for pin in definition.terminals:
            px, py, _ = project.endpoint(Terminal(component_id=part.id, terminal_id=pin))
            anchor = SubElement(root, "circle", cx=str(px), cy=str(py), r="1.5", fill="#edbf63")
            SubElement(anchor, "title").text = pin
        label = SubElement(root, "text", x=str(x), y=str(y - definition.dimensions[1]/2 - 5),
                           attrib={"font-size": "4", "text-anchor": "middle", "fill": "#e0e9f3"})
        label.text = " · ".join(filter(None, (part.name, value_text(part))))
    path.write_bytes(tostring(root, encoding="utf-8", xml_declaration=True))
