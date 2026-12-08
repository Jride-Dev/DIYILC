"""Bundled demonstration circuits."""

from .model import Project, Terminal, Wire, catalog


def make_demo(strat: bool = False) -> Project:
    project = Project(name="Strat wiring layout" if strat else "Single-coil and humbucker")
    definitions = catalog()

    def part(key, x, y):
        return project.add(key, definitions[key], x, y)

    def connect(source, pin, target, destination, color="#e7a45d", controls=()):
        wire = Wire(source=Terminal(component_id=source.id, terminal_id=pin),
                    destination=Terminal(component_id=target.id, terminal_id=destination),
                    color=color, controls=list(controls))
        project.wires[wire.id] = wire

    neck = part("strat", 0, 0)
    selector = part("switch-5" if strat else "switch-3", 75, 35)
    volume = part("pot-250-audio" if strat else "pot-500-audio", 125, 35)
    capacitor = part("cap-47", 125, 120)
    jack = part("jack-ts", 190, 80)
    connect(neck, "start", selector, "a")
    connect(neck, "finish", volume, "case", "#a6b1c4", [(-20, 110, 5), (105, 110, 5)])
    if strat:
        for pin, y in (("b", 40), ("c", 80)):
            pickup = part("strat", 0, y)
            connect(pickup, "start", selector, pin)
            connect(pickup, "finish", volume, "case", "#a6b1c4")
        for pin, x in (("a", 75), ("b", 175)):
            tone = part("pot-250-audio", x, 90)
            connect(selector, pin, tone, "1")
            connect(tone, "2", capacitor, "a", "#35bdab")
            connect(tone, "case", volume, "case", "#a6b1c4")
    else:
        bridge = part("humbucker", 0, 60)
        connect(bridge, "a_start", selector, "b")
        connect(bridge, "a_finish", bridge, "b_start", "#35bdab")
        connect(bridge, "b_finish", volume, "case", "#a6b1c4")
        connect(bridge, "shield", volume, "case", "#a6b1c4")
        connect(volume, "2", capacitor, "a", "#35bdab")
    connect(selector, "common", volume, "1")
    connect(volume, "3", volume, "case", "#a6b1c4")
    connect(volume, "2", jack, "tip", "#e86269")
    connect(volume, "case", jack, "sleeve", "#a6b1c4")
    connect(capacitor, "b", volume, "case", "#a6b1c4")
    return project
