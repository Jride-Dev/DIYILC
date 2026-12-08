"""Headless command line for DIYILC."""

from pathlib import Path

import typer

from .electrical import analyze
from .model import Project, catalog, load, save
from .vector import svg

app = typer.Typer(no_args_is_help=True)
projects = typer.Typer(no_args_is_help=True)
components = typer.Typer(no_args_is_help=True)
exports = typer.Typer(no_args_is_help=True)
app.add_typer(projects, name="project")
app.add_typer(components, name="components")
app.add_typer(exports, name="export")


def perform(operation, *args):
    try:
        return operation(*args)
    except (OSError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error


@components.command("list")
def list_components() -> None:
    for key, definition in catalog().items():
        typer.echo(f"{key}\t{definition.category}\t{definition.name}")


@components.command("audit")
def audit_components() -> None:
    """Report property evidence gaps without misclassifying an entire product as verified."""
    import json
    from .engineering import validation_issues
    records=[]
    for key,definition in catalog().items():
        if definition.engineering:
            records.append({"id":key,"manufacturer":definition.engineering.manufacturer_id,
                            "status":definition.engineering.verification_summary,
                            "gaps":validation_issues(definition)})
    typer.echo(json.dumps(records,indent=2))


@projects.command()
def new(name: str = typer.Option(...), output: Path = typer.Option(...)) -> None:
    perform(save, Project(name=name), output)


@projects.command()
def validate(path: Path) -> None:
    perform(load, path)
    typer.echo("Project is valid")


@projects.command()
def info(path: Path) -> None:
    project = perform(load, path)
    typer.echo(f"{project.name} | {project.instrument_type} | Format {project.format_version}")
    typer.echo(f"{len(project.components)} components, {len(project.wires)} wires")


@projects.command("analyze")
def analyze_project(
    path: Path,
    isolate: list[str] = typer.Option([], help="Expected isolation: component-id:pin,component-id:pin"),
) -> None:
    project = perform(load, path)
    result = analyze(project)
    isolation_pairs = []
    for rule in isolate:
        members = [tuple(value.strip().rsplit(":", 1)) for value in rule.split(",")]
        if len(members) != 2 or any(len(item) != 2 or not result.net_for(item) for item in members):
            raise typer.BadParameter(f"Unknown or malformed terminal pair {rule!r}", param_hint="--isolate")
        if members[0] == members[1]:
            raise typer.BadParameter("Choose two distinct terminals", param_hint="--isolate")
        isolation_pairs.append(tuple(members))
    for index, net in enumerate(result.nets, 1):
        members = ", ".join(f"{project.components[key].name} [{key}] / {pin}" for key, pin in net)
        typer.echo(f"Net {index}: {members}")
    typer.echo(f"{len(result.unwired)} unwired terminals, {len(result.switch_contacts)} closed switch contacts")
    shorts = result.direct_shorts(isolation_pairs)
    for first, second in shorts:
        typer.echo(f"Direct short: {first[0]}:{first[1]} to {second[0]}:{second[1]}", err=True)
    if shorts:
        raise typer.Exit(2)


@exports.command("svg")
def export_svg(path: Path, output: Path = typer.Option(...)) -> None:
    perform(svg, perform(load, path), output)


@app.command()
def gui() -> None:
    from .desktop import main
    main()


@projects.command("diagnose")
def diagnose_project(path: Path):
    """Separate structural validity from supported electrical topology."""
    import json
    from .validation import electrical_validation
    typer.echo(json.dumps(electrical_validation(perform(load,path)),indent=2))


@projects.command('import-schematic')
def import_schematic(source:Path,output:Path=typer.Option(...),accept_provisional:bool=typer.Option(False)):
    """Offline structured import with explicit acceptance of unresolved physical envelopes."""
    from .schematic_import import read_source
    from .schematic_layout import generate_project
    project=perform(generate_project,perform(read_source,source),None,accept_provisional)
    perform(save,project,output)
    typer.echo(f'Saved {len(project.components)} components; packages provisional. Review in the editor.')


@projects.command('compare-source')
def compare_imported_source(path:Path):
    import json
    from .schematic_layout import compare_source
    result=perform(compare_source,perform(load,path));typer.echo(json.dumps(result,indent=2))
    if not result['connectivity_match']:raise typer.Exit(2)


@projects.command("trace")
def trace_project(path: Path, start: str, finish: str):
    import json
    from .validation import trace_terminals
    from .model import Terminal
    def terminal(value):
        owner,identity=value.rsplit(':',1)
        return Terminal(component_id=owner,terminal_id=identity)
    typer.echo(json.dumps(perform(trace_terminals,perform(load,path),terminal(start),terminal(finish)),indent=2))
