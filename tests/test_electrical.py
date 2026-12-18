from pathlib import Path

import pytest
from typer.testing import CliRunner

from diyilc.cli import app
from diyilc.electrical import analyze, pin
from diyilc.model import Project, Terminal, Wire, catalog, load, save


def test_dual_pole_strat_all_positions_and_rotation():
    project = Project()
    switch = project.add("strat-blade", catalog()["strat-blade"], 0, 0)
    for position, expected in enumerate(((1,), (1, 2), (2,), (2, 3), (3,)), 1):
        switch.properties["position"] = position
        switch.place(10, 0, 90 * position)
        result = analyze(project)
        for pole in "ab":
            assert set(result.net_for((switch.id, f"{pole}0"))) == {
                (switch.id, f"{pole}{pin}") for pin in (0, *expected)
            }


def test_center_off_has_no_closed_contacts():
    project = Project()
    switch = project.add("dpdt-center-off", catalog()["dpdt-center-off"], 0, 0)
    switch.properties["position"] = 2
    assert not analyze(project).switch_contacts


def test_pickup_terminal_ids_are_independent_of_wire_colors():
    definitions = catalog()
    assert set(definitions["tele-bridge-3"].terminals) == {"start", "finish", "ground"}
    assert set(definitions["humbucker"].terminals) == {
        "a_start", "a_finish", "b_start", "b_finish", "shield"
    }


def test_multiple_wires_and_passive_isolation():
    project = Project()
    definitions = catalog()
    jack = project.add("jack-ts", definitions["jack-ts"], 0, 0)
    resistor = project.add("res-1000", definitions["res-1000"], 20, 0)
    pickup = project.add("strat", definitions["strat"], 0, 40)
    hot = Terminal(component_id=jack.id, terminal_id="tip")
    ground = Terminal(component_id=jack.id, terminal_id="sleeve")
    for source, owner, terminal in ((hot, resistor, "a"), (ground, resistor, "b"),
                                     (hot, pickup, "start")):
        wire = Wire(source=source, destination=Terminal(component_id=owner.id, terminal_id=terminal))
        project.wires[wire.id] = wire
    result = analyze(project)
    assert len(result.net_for(pin(hot))) == 3
    assert not result.direct_shorts([(pin(hot), pin(ground))])
    wire = Wire(source=hot, destination=ground)
    project.wires[wire.id] = wire
    assert analyze(project).direct_shorts([(pin(hot), pin(ground))])
    wire.destination = Terminal(component_id=jack.id, terminal_id="missing")
    assert analyze(project).invalid_endpoints == [(wire.id, "destination", pin(wire.destination))]


@pytest.mark.parametrize("filename", sorted(map(Path, Path(__file__).with_name("shipped_examples.txt").read_text().splitlines())))
def test_example_round_trip_and_cli(filename, tmp_path):
    project = load(filename)
    path = tmp_path / filename.name
    save(project, path)
    assert load(path) == project
    result = CliRunner().invoke(app, ["project", "analyze", str(path)])
    assert result.exit_code == 0, result.output
    assert "Net 1:" in result.output
    if filename.stem == "intentional_output_short":
        owner = next(iter(project.components))
        expected = [((owner, "tip"), (owner, "sleeve"))]
        assert analyze(project).direct_shorts(expected) == expected

        result = CliRunner().invoke(app, [
            "project", "analyze", str(path), "--isolate", f"{owner}:tip,{owner}:sleeve",
        ])
        assert result.exit_code == 2
        assert "Direct short" in result.output


def test_resistor_bands_match_resistance_and_tolerance():
    from diyilc.vector import resistor_bands

    project = Project()
    resistor = project.add("res-2200", catalog()["res-2200"], 0, 0)
    assert resistor_bands(resistor) == ("#bd222b", "#bd222b", "#bd222b", "#c6a454")
    resistor.properties["tolerance_percent"] = 1
    assert resistor_bands(resistor)[-1] == "#694222"
    resistor.properties["resistance_ohms"] = 2210
    assert not resistor_bands(resistor)


def test_tele_example_selects_neck_both_bridge():
    project = load(Path("examples/tele_ss.diyilc"))
    parts = {part.definition_id: part.id for part in project.components.values()}
    switch = project.components[parts["tele-blade"]]
    for position, expected in enumerate((
            {"tele-neck-3"}, {"tele-neck-3", "tele-bridge-3"}, {"tele-bridge-3"}), 1):
        switch.properties["position"] = position
        net = analyze(project).net_for((parts["pot-500-audio"], "1"))
        actual = {pickup for pickup in ("tele-neck-3", "tele-bridge-3")
                  if (parts[pickup], "start") in net}
        assert actual == expected
