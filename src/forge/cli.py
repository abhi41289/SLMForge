"""Command-line entry point: `forge`."""

from __future__ import annotations

from pathlib import Path

import typer

from forge.answer_key import load_answer_key
from forge.bridge import BridgeClient
from forge.report.markdown import render
from forge.runner import RunConfig, Runner
from forge.scoring import score_run
from forge.store import RunStore, new_run_id
from forge.targets import STAGES, load_target

app = typer.Typer(help="SLM Forge: evaluate small local models on real tasks.", no_args_is_help=True)
target_app = typer.Typer(help="Work with app targets.", no_args_is_help=True)
fixture_app = typer.Typer(help="Work with fixtures.", no_args_is_help=True)
app.add_typer(target_app, name="target")
app.add_typer(fixture_app, name="fixture")

RESULTS = Path("results")


def _target_path(target: Path) -> Path:
    return target / "target.yaml" if target.is_dir() else target


@target_app.command("validate")
def target_validate(path: Path) -> None:
    """Validate a target.yaml and all of its fixtures."""
    path = _target_path(path)
    target = load_target(path)
    for name in target.fixtures:
        key = load_answer_key(path.parent / "fixtures" / name)
        typer.echo(
            f"  fixture {name} v{key.version}: {len(key.flows)} flows, "
            f"{len(key.specs)} specs, {len(key.variants)} variants"
        )
    typer.echo(f"ok: {target.name}@{target.version}, {len(target.stages)} stages")


@app.command()
def run(
    target: Path = typer.Argument(..., help="Target directory or target.yaml"),
    models: str = typer.Option(..., help="Comma-separated model tags, e.g. ollama/qwen2.5:3b"),
    fixtures: str = typer.Option("", help="Comma-separated fixtures (default: all in target.yaml)"),
    stages: str = typer.Option(",".join(STAGES), help="Comma-separated stages"),
    results: Path = typer.Option(RESULTS, help="Results directory"),
    resume: str = typer.Option("", help="Run id to resume"),
    seed: int = typer.Option(0),
    repeat: int = typer.Option(1, help="Number of trials per case (pass^k needs k>1)"),
) -> None:
    """Run each stage for each model on each fixture, and store the results."""
    if repeat < 1:
        raise typer.BadParameter("--repeat must be >= 1")
    path = _target_path(target)
    t = load_target(path)
    run_id = resume or new_run_id()
    config = RunConfig(
        target=t,
        target_dir=path.parent,
        models=[m.strip() for m in models.split(",") if m.strip()],
        fixtures=[f.strip() for f in fixtures.split(",") if f.strip()] or t.fixtures,
        stages=[s.strip() for s in stages.split(",") if s.strip()],
        store=RunStore(results, run_id),
        seed=seed,
        repeat=repeat,
    )
    status = Runner(config, BridgeClient(t.bridge, cwd=Path.cwd()), log=typer.echo).run()
    typer.echo(f"run {run_id}: {status}")
    typer.echo(f"report: forge report {path.parent} --run {run_id}")


@app.command()
def report(
    target: Path = typer.Argument(..., help="Target directory or target.yaml"),
    run_id: str = typer.Option("", "--run", help="Run id (default: latest)"),
    results: Path = typer.Option(RESULTS, help="Results directory"),
) -> None:
    """Score a stored run and write report.md next to it."""
    path = _target_path(target)
    run_id = run_id or RunStore.latest(results)
    store = RunStore(results, run_id)
    rows = store.rows()
    scores = score_run(rows, path.parent / "fixtures")
    out = store.dir / "report.md"
    out.write_text(render(store.read_manifest(), scores, rows), encoding="utf-8")
    typer.echo(f"wrote {out}")


@fixture_app.command("serve")
def fixture_serve(fixture: Path, variant: str = "", port: int = 8801) -> None:
    """Serve a fixture app (healthy, or with --variant) until Ctrl-C."""
    import time

    from forge.fixture_server import FixtureServer

    with FixtureServer(fixture, variant=variant or None, port=port) as srv:
        typer.echo(f"serving {fixture.name} ({variant or 'healthy'}) at {srv.url()}")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


@fixture_app.command("selftest")
def fixture_selftest(fixture: Path) -> None:
    """Check the answer key against the app: reference specs pass when healthy and fail on each variant."""
    from forge.executor import run_spec
    from forge.fixture_server import FixtureServer

    key = load_answer_key(fixture)
    failures = 0
    with FixtureServer(fixture, host="127.0.0.1") as srv:
        for spec in key.specs:
            status, err = run_spec(spec.render(srv.url()))
            ok = status == "passed"
            failures += not ok
            typer.echo(f"{'ok  ' if ok else 'FAIL'} healthy/{spec.id}: {status} {err or ''}")
    for variant in key.variants:
        with FixtureServer(fixture, variant=variant.id, host="127.0.0.1") as srv:
            for spec_id in variant.affects:
                status, err = run_spec(key.spec(spec_id).render(srv.url()))
                ok = status == "failed"
                failures += not ok
                typer.echo(f"{'ok  ' if ok else 'FAIL'} {variant.id}/{spec_id} ({variant.kind}): {status} {err or ''}")
    if failures:
        raise typer.Exit(code=1)
    typer.echo("all fixture checks passed")
