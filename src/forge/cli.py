"""Command-line entry point: `forge`."""

from __future__ import annotations

from pathlib import Path

import typer

from forge.targets import load_target

app = typer.Typer(help="SLM Forge: evaluate small local models on real tasks.")
target_app = typer.Typer(help="Work with app targets.")
app.add_typer(target_app, name="target")


@target_app.command("validate")
def target_validate(path: Path) -> None:
    """Validate a target.yaml file."""
    target = load_target(path)
    typer.echo(f"ok: {target.name}@{target.version}, {len(target.stages)} stages")


@app.command()
def run(target: Path, models: str = typer.Option(..., help="Comma-separated model tags")) -> None:
    """Run a target's stages for each model (Phase 3)."""
    raise typer.Exit(code=_not_yet("run"))


@app.command()
def report(run_id: str) -> None:
    """Render the report for a stored run (Phase 4)."""
    raise typer.Exit(code=_not_yet("report"))


def _not_yet(cmd: str) -> int:
    typer.echo(f"forge {cmd}: not implemented yet", err=True)
    return 2
