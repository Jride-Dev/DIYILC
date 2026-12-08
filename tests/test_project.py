from xml.etree.ElementTree import parse

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from diyilc.cli import app
from diyilc.demo import make_demo
from diyilc.model import Project, Terminal, Wire, catalog, load, save
from diyilc.units import parse_value
from diyilc.vector import svg


def test_catalog():
    definitions = catalog()
    assert {"gibson-toggle", "tele-blade", "strat-blade", "dpdt-center-off"} <= definitions.keys()
    assert set(definitions["pot-500-audio"].terminals) == {"1", "2", "3", "case"}
    assert set(definitions["jack-trs"].terminals) == {"tip", "ring", "sleeve"}
    for definition in definitions.values():
        for state in definition.states:
            for pair in state:
                assert set(pair) <= definition.terminals.keys()


def test_value_units():
    assert parse_value("500 kΩ", "Ω") == 500000
    assert parse_value("0.047 µF", "F") == pytest.approx(47e-9)
    with pytest.raises(ValueError):
        parse_value("12 kΩ", "F")


def test_terminal_transform_and_connections():
    project = make_demo()
    wire = next(iter(project.wires.values()))
    part = project.components[wire.source.component_id]
    before = project.endpoint(wire.source)
    part.place(10, 20, 90)
    assert project.endpoint(wire.source) == pytest.approx((10-before[1], 20+before[0], before[2]))
    assert project.wire_path(wire)[0] == project.endpoint(wire.source)
    assert wire.conductor_mm == pytest.approx(0.511, abs=0.002)
    assert wire.insulation_mm > wire.conductor_mm
    project.remove(part.id)
    assert wire.id not in project.wires
    Project.model_validate(project.model_dump())


@pytest.mark.parametrize("strat", [False, True])
def test_roundtrip_and_export(tmp_path, strat):
    project = make_demo(strat)
    path = tmp_path / "layout.diyilc"
    save(project, path)
    first = path.read_bytes()
    assert load(path) == project
    save(load(path), path)
    assert path.read_bytes() == first
    output = tmp_path / "layout.svg"
    svg(load(path), output)
    root = parse(output).getroot()
    assert len(root.findall("{*}polyline")) == len(project.wires)


def test_reject_bad_data():
    project = make_demo()
    part = next(iter(project.components.values()))
    part.definition_id = "unknown"
    with pytest.raises(ValidationError, match="missing definition"):
        Project.model_validate(project.model_dump())
    project = make_demo()
    wire = next(iter(project.wires.values()))
    wire.source = Terminal(component_id=wire.source.component_id, terminal_id="unknown")
    with pytest.raises(ValidationError, match="Unknown wire endpoint"):
        Project.model_validate(project.model_dump())
    with pytest.raises(ValidationError, match="Insulated diameter"):
        Wire(source=wire.source, destination=wire.destination, awg=22, insulation_mm=0.1)


def test_cli(tmp_path):
    runner = CliRunner()
    path = str(tmp_path / "new.diyilc")
    output = str(tmp_path / "new.svg")
    for args in (["components", "list"],
                 ["project", "new", "--name", "Bench layout", "--output", path],
                 ["project", "info", path], ["project", "validate", path],
                 ["export", "svg", path, "--output", output]):
        result = runner.invoke(app, args)
        assert result.exit_code == 0, result.output
