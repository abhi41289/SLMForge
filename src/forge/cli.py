"""Command-line entry point: `forge`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import typer

from forge.aggregate import aggregate, evidence_notes, format_verdict, qualifies
from forge.answer_key import fixture_hash, load_answer_key
from forge.bridge import BridgeClient
from forge.cases import cases_from_rows, generation_call_seconds
from forge.report.markdown import render
from forge.runner import CollectionMismatch, RepeatMismatch, RunConfig, Runner, resolve_repeat
from forge.scoring import score_run
from forge.store import RunStore, new_run_id
from forge.targets import STAGES, Target, load_target

app = typer.Typer(help="SLM Forge: evaluate small local models on real tasks.", no_args_is_help=True)
target_app = typer.Typer(help="Work with app targets.", no_args_is_help=True)
fixture_app = typer.Typer(help="Work with fixtures.", no_args_is_help=True)
app.add_typer(target_app, name="target")
app.add_typer(fixture_app, name="fixture")

RESULTS = Path("results")


def _target_path(target: Path) -> Path:
    return target / "target.yaml" if target.is_dir() else target


def heal_case_status(cosmetic: int, bug: int, need_cosmetic: int, need_bug: int) -> str:
    """Each configured minimum is checked on its own. A zero minimum is already met."""
    if cosmetic >= need_cosmetic and bug >= need_bug:
        return "ok"
    return f"insufficient; need {need_cosmetic} + {need_bug}"


def _note_rescore(run_id: str, target: Target, manifest: dict[str, Any], fixtures_dir: Path) -> None:
    """Say when a stored run was collected under a different target, pin, or fixture hash."""
    notes: list[str] = []
    stored = manifest.get("target")
    stored_target = stored if isinstance(stored, dict) else {}
    stored_name = stored_target.get("name")
    if stored_name and stored_name != target.name:
        notes.append(f"stored target {stored_name} is not {target.name}")
    pin = stored_target.get("pin")
    stored_pin = pin.get("commit") if isinstance(pin, dict) else None
    current_pin = target.pin.commit if target.pin else None
    if stored_pin and current_pin and stored_pin != current_pin:
        notes.append("stored pin does not match the target pin")
    fixtures = manifest.get("fixtures")
    if isinstance(fixtures, dict):
        for name, info in fixtures.items():
            stored_hash = info.get("hash") if isinstance(info, dict) else None
            fixture_dir = fixtures_dir / str(name)
            if stored_hash and fixture_dir.is_dir() and stored_hash != fixture_hash(fixture_dir):
                notes.append(f"fixture {name} changed since the run")
    if notes:
        typer.echo(f"{run_id}: rescore, not a verdict on the current target ({'; '.join(notes)})")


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
    cosmetic = bug = 0
    for name in target.fixtures:
        key = load_answer_key(path.parent / "fixtures" / name)
        for variant in key.variants:
            if variant.kind == "cosmetic":
                cosmetic += len(variant.affects)
            else:
                bug += len(variant.affects)
    need_cosmetic = int(target.min_cases.get("heal_success", 0))
    need_bug = int(target.min_cases.get("bug_catch", 0))
    heal_status = heal_case_status(cosmetic, bug, need_cosmetic, need_bug)
    typer.echo(f"heal cases: {cosmetic} cosmetic, {bug} bug ({heal_status})")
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
    repeat: int | None = typer.Option(
        None, "--repeat", min=1, help="Trials per case. Omit on resume to keep the stored count. pass^5 needs 5."
    ),
) -> None:
    """Run each stage for each model on each fixture, and store the results."""
    path = _target_path(target)
    t = load_target(path)
    run_id = resume or new_run_id()
    store = RunStore(results, run_id)
    try:
        repeat_count = resolve_repeat(store, repeat)
    except RepeatMismatch as exc:
        raise typer.BadParameter(str(exc)) from exc
    config = RunConfig(
        target=t,
        target_dir=path.parent,
        models=[m.strip() for m in models.split(",") if m.strip()],
        fixtures=[f.strip() for f in fixtures.split(",") if f.strip()] or t.fixtures,
        stages=[s.strip() for s in stages.split(",") if s.strip()],
        store=store,
        seed=seed,
        repeat=repeat_count,
    )
    try:
        status = Runner(config, BridgeClient(t.bridge, cwd=Path.cwd()), log=typer.echo).run()
    except (RepeatMismatch, CollectionMismatch) as exc:
        raise typer.BadParameter(str(exc)) from exc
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


@app.command()
def recommend(
    target: Path = typer.Argument(..., help="Target directory or target.yaml"),
    run_id: str = typer.Option("", "--run", help="Run id (default: latest)"),
    results: Path = typer.Option(RESULTS, help="Results directory"),
) -> None:
    """Say which stored models qualify for which stage.

    Below the case minimum the line says insufficient evidence. It does not call the model a pass or a fail.
    """
    path = _target_path(target)
    t = load_target(path)
    run_id = run_id or RunStore.latest(results)
    store = RunStore(results, run_id)
    manifest = store.read_manifest()
    raw = store.rows()
    cases = cases_from_rows(raw, path.parent / "fixtures", t.thresholds)
    rows = aggregate(
        cases,
        repeat=int(manifest.get("repeat") or 1),
        min_cases=t.min_cases,
        call_latencies=generation_call_seconds(raw),
    )
    _note_rescore(run_id, t, manifest, path.parent / "fixtures")
    models = list(manifest.get("models") or [])
    for case in cases:
        if case.model not in models:
            models.append(case.model)
    stages = [stage.name for stage in t.stages]
    if not models:
        typer.echo(f"{run_id}: no cases")
        return
    for model in models:
        for stage in stages:
            ok, reasons = qualifies(model, stage, rows, thresholds=t.thresholds, time_budget_s=t.time_budget_s)
            typer.echo(format_verdict(model, stage, ok, reasons, evidence_notes(model, stage, rows)))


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
