"""Phase 4 catalog layers. All generic mechanical geometry is explicitly provisional."""
from .model import Definition, ElectricalSpecification, PhysicalPackage

POT_ID = "pot.standard.single_gang"
POT_PACKAGES = (16, 24, 25, 28)


def pot_package(diameter=24, *, terminal_ids=("lug_1", "wiper", "lug_3", "case_ground"), **mechanical):
    if not 4 <= diameter <= 100:
        raise ValueError("Housing diameter must be between 4 and 100 mm")
    specs = dict(housing_diameter_mm=diameter, housing_depth_mm=10,
                 shaft_diameter_mm=6, shaft_length_mm=15, bushing_diameter_mm=8,
                 bushing_length_mm=6, shaft_type="split", shaft_surface="knurled",
                 mounting_standard="metric", terminal_width_mm=3.2, terminal_depth_mm=2.5,
                 terminal_height_mm=1.3)
    specs.update(mechanical)
    for key, value in specs.items():
        if key.endswith("_mm") and (isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0):
            raise ValueError(f"{key} must be positive")
    if specs["shaft_type"] not in ("split", "solid"):
        raise ValueError("Invalid shaft type")
    if specs["shaft_surface"] not in ("knurled", "smooth"):
        raise ValueError("Invalid shaft surface")
    if specs["mounting_standard"] not in ("metric", "imperial"):
        raise ValueError("Invalid mounting standard")
    if set(terminal_ids) == {"1", "2", "3", "case"}:
        terminal_ids = ("1", "2", "3", "case")
    elif set(terminal_ids) == {"lug_1", "wiper", "lug_3", "case_ground"}:
        terminal_ids = ("lug_1", "wiper", "lug_3", "case_ground")
    else:
        raise ValueError("Unsupported potentiometer terminal roles")
    depth = specs["housing_depth_mm"]
    points = ((-diameter*.25, diameter/2+3, 2), (0, diameter/2+3, 2),
              (diameter*.25, diameter/2+3, 2), (0, -diameter*.35, depth))
    suffix = f"{diameter:g}mm" if diameter in POT_PACKAGES else "custom"
    return PhysicalPackage(id=f"package.pot.round.{suffix}", dimensions=(diameter, diameter, depth),
                           terminals=dict(zip(terminal_ids, points)), mechanical=specs)


def physical_packages():
    return {p.id: p for p in (pot_package(d) for d in POT_PACKAGES)}


def electrical_specifications():
    specs = {}
    for resistance, slug in ((25000,"25k"),(50000,"50k"),(100000,"100k"),(250000,"250k"),
                             (300000,"300k"),(500000,"500k"),(1000000,"1m")):
        for taper in ("audio", "linear", "reverse_audio", "custom"):
            spec = ElectricalSpecification(id=f"electrical.pot.{slug}.{taper}",
                values={"resistance_ohms": resistance, "taper": taper},
                terminal_roles={"lug_1":"outer", "wiper":"wiper", "lug_3":"outer", "case_ground":"housing"})
            specs[spec.id] = spec
    return specs


def switch_definition(key, name, poles, selections, *, super_switch=False, documentation=None):
    count = max(max(row) for row in selections)
    terminals, roles, labels = {}, {}, {}
    for pole_index, pole in enumerate(poles):
        # A physical bank holds two isolated poles on a super switch.
        row = pole_index // 2 if super_switch else pole_index
        group = pole_index % 2 if super_switch else 0
        throws = [f"throw_{n}" for n in range(1, count+1)]
        if super_switch:
            order = (["common"] + list(reversed(throws))) if group == 0 else (list(reversed(throws)) + ["common"])
        else:
            order = (throws + ["common"]) if row == 0 else (["common"] + throws)
        for index, role in enumerate(order):
            terminal = f"pole_{pole}_{role}"
            x = (index - count/2) * 5 + ((group-.5)*34 if super_switch else 0)
            terminals[terminal] = (x, (-1 if row == 0 else 1)*11, 3)
            roles[terminal] = f"pole_{pole}:{role}"
            labels[terminal] = f"{pole.upper()} {'C (common)' if role == 'common' else role.replace('_', ' ')}"
    matrix = [[(f"pole_{pole}_common", f"pole_{pole}_throw_{n}")
               for pole in poles for n in throws] for throws in selections]
    package = PhysicalPackage(id=f"package.{key}", dimensions=(66 if super_switch else 40, 17, 14),
        terminals=terminals, mechanical={"terminal_width_mm":3.2,"terminal_depth_mm":2.5,"terminal_height_mm":1.3})
    electrical = ElectricalSpecification(id=f"electrical.{key}", terminal_roles=roles,
        contact_matrix=matrix, verification="provisional")
    return Definition(definition_id=key, type_id="switch", name=name,
        category="Switches/Blade Switches/" + ("Super Switches" if super_switch else f"{len(selections)}-Way"),
        shape="switch", dimensions=package.dimensions, terminals=terminals,
        properties={"position":1}, color="#486458", variant="phase4-blade",
        physical_package=package, electrical_specification=electrical, terminal_labels=labels,
        documentation=documentation or [],
        dimension_source="Provisional footprint; verify physical lug order and lever orientation with continuity meter")


def extend_catalog(definitions):
    types = {"pot":"potentiometer", "cap":"capacitor", "jack":"output_jack", "junction":"ground_terminal"}
    for key, definition in definitions.items():
        definition.definition_id = key  # Existing IDs are permanent legacy IDs, never rename them.
        definition.type_id = types.get(definition.shape, definition.shape)
        if definition.shape == "pot":
            definition.catalog_visible = False
        if definition.physical_package is None:
            definition.physical_package = PhysicalPackage(id=f"package.legacy.{key}",
                dimensions=definition.dimensions, terminals=definition.terminals.copy())
        if definition.electrical_specification is None:
            definition.electrical_specification = ElectricalSpecification(id=f"electrical.legacy.{key}",
                values=definition.properties.copy(), terminal_roles={t:t for t in definition.terminals},
                contact_matrix=definition.states)
    packages = physical_packages()
    spec = electrical_specifications()["electrical.pot.500k.audio"]
    for diameter in (*POT_PACKAGES, "custom"):
        package = packages[f"package.pot.round.{diameter}mm"] if diameter != "custom" else pot_package(24).model_copy(update={"id":"package.pot.round.custom"})
        key = POT_ID if diameter == 24 else f"{POT_ID}.{diameter}"
        definitions[key] = Definition(definition_id=key, type_id="potentiometer",
            name=f"{'Custom' if diameter == 'custom' else str(diameter)+' mm'} potentiometer",
            category="Potentiometers", shape="pot", dimensions=package.dimensions, terminals=package.terminals,
            properties=spec.values.copy(), color="#9b9c91", variant="phase4-pot",
            physical_package=package, electrical_specification=spec,
            terminal_labels={"lug_1":"Lug 1", "wiper":"Wiper (lug 2)","lug_3":"Lug 3","case_ground":"Housing ground"})
    entries = [
        ("switch.blade.3way.conventional", "Conventional 3-way blade", "ab", [(1,),(2,),(3,)], False),
        ("switch.blade.4way.tele", "Tele 4-way blade (provisional)", "ab", [(1,),(2,),(3,),(4,)], False),
        ("switch.blade.5way.strat", "Conventional Strat 5-way blade", "ab", [(1,),(1,2),(2,),(2,3),(3,)], False),
        ("switch.blade.5way.fender_super_0992251000", "Fender Super Switch 0992251000 (provisional footprint)", "abcd", [(1,),(2,),(3,),(4,),(5,)], True),
        ("switch.blade.5way.oak_grigsby_super", "Oak Grigsby 4-pole Super Switch (provisional footprint)", "abcd", [(1,),(2,),(3,),(4,),(5,)], True),
    ]
    from importlib.resources import files
    import json
    evidence = json.loads(files("diyilc").joinpath("switch_sources.json").read_text(encoding="utf-8"))
    for key, name, poles, selections, super_switch in entries:
        definition = switch_definition(key,name,poles,selections,super_switch=super_switch,
                                       documentation=[evidence[key]])
        definition.electrical_specification.verification = evidence[key]["contact_verification"]
        definition.physical_package.orientation = evidence[key]["viewing_orientation"]
        definitions[key] = definition
    return definitions


def package_lookup(package_id):
    for definition in extend_catalog({}).values():
        package = definition.physical_package
        if package and package.id == package_id:
            return package.model_copy(deep=True)
    from .model import catalog
    for definition in catalog().values():
        if definition.physical_package.id == package_id:
            return definition.physical_package.model_copy(deep=True)
    raise KeyError(package_id)


def electrical_lookup(specification_id):
    presets = electrical_specifications()
    if specification_id in presets:
        return presets[specification_id].model_copy(deep=True)
    from .model import catalog
    for definition in catalog().values():
        if definition.electrical_specification.id == specification_id:
            return definition.electrical_specification.model_copy(deep=True)
    raise KeyError(specification_id)


def make_phase4_demo():
    from .model import Project, Terminal, Wire, catalog
    definitions = catalog()
    project = Project(name="Phase 4 switch and potentiometer comparison",
        description="Lug labels enabled from View. Mechanical dimensions are provisional. "
                    "Four-way and Fender-specific contact mapping requires continuity-meter verification.")
    switches = []
    for index, key in enumerate(k for k in definitions if k.startswith("switch.blade.")):
        part = project.add(key, definitions[key], index*160, 0)
        part.name = ("3-way blade", "Tele 4-way [provisional]", "Strat 5-way", "Fender Super [provisional]", "Oak Super")[index]
        switches.append(part)
    for index, (diameter, resistance) in enumerate(((16,1000000),(24,250000),(25,50000),(28,500000),(21,300000))):
        key = POT_ID if diameter == 24 else f"{POT_ID}.{diameter if diameter in POT_PACKAGES else 'custom'}"
        part = project.add(key, definitions[key], index*160, 85)
        part.name = f"{diameter} mm pot"
        part.properties["resistance_ohms"] = resistance
        if diameter == 21:
            project.set_package(part.id, pot_package(21))
        wire = Wire(source=Terminal(component_id=switches[index].id, terminal_id="pole_a_common"),
                    destination=Terminal(component_id=part.id, terminal_id="wiper"))
        project.wires[wire.id] = wire
    return project
