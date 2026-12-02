"""forge run + forge report end to end, with the fake bridge and the real fixture server."""

from pathlib import Path

from forge.bridge import BridgeClient
from forge.cases import cases_from_rows
from forge.report.markdown import render
from forge.runner import RunConfig, Runner
from forge.scoring import score_run
from forge.store import RunStore
from forge.targets import Target
from tests.conftest import ARGUS, ROOT


def _run(
    target: Target,
    tmp_path: Path,
    models: list[str],
    run_id: str = "r1",
    *,
    repeat: int = 1,
) -> RunStore:
    store = RunStore(tmp_path, run_id)
    config = RunConfig(
        target=target,
        target_dir=ARGUS,
        models=models,
        fixtures=["shop-lite"],
        stages=["discover", "generate", "heal"],
        store=store,
        repeat=repeat,
    )
    Runner(config, BridgeClient(target.bridge, cwd=ROOT), log=lambda _: None).run()
    return store


def test_good_model_beats_sloppy_model(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good", "ollama/sloppy"])
    scores = score_run(store.rows(), ARGUS / "fixtures")
    good, sloppy = scores["ollama/good"].metrics(), scores["ollama/sloppy"].metrics()

    assert good["flow_recall"] == 1.0
    assert good["healthy_pass_rate"] == 1.0
    assert good["heal_success_rate"] == 1.0
    assert good["false_heal_rate"] == 0.0

    assert sloppy["flow_recall"] == 0.25
    assert sloppy["valid_spec_rate"] == 0.5
    assert sloppy["false_heal_rate"] == 1.0
    assert set(scores["ollama/sloppy"].heal["shop-lite"].false_heals) == {
        "b1-wrong-total/s-cart",
        "b2-checkout-broken/s-checkout",
        "b3-payment-failed/s-checkout",
    }


def test_manifest_records_reproducibility_fields(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good"])
    m = store.read_manifest()
    assert m["status"] == "complete"
    assert m["schema_version"] == 1
    assert m["runtime"]["name"] == "ollama"
    assert m["prompt_version"] == fake_target.pin.commit if fake_target.pin else None
    assert len(m["fixtures"]["shop-lite"]["hash"]) == 64
    assert m["models"] == ["ollama/good"]
    assert m["repeat"] == 1
    assert "machine" in m and m["spent_usd"] > 0
    row = store.rows()[0]
    assert row["schema_version"] == 1
    assert row["trial"] == 0


def test_resume_skips_finished_cases(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good"])
    before = len(store.rows())
    _run(fake_target, tmp_path, ["ollama/good"])
    assert len(store.rows()) == before


def test_repeat_writes_one_row_per_trial(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good"], repeat=3)
    rows = store.rows()
    assert store.read_manifest()["repeat"] == 3
    heal = [r for r in rows if r["stage"] == "heal"]
    by_case: dict[str, set[int]] = {}
    for r in heal:
        by_case.setdefault(r["case"], set()).add(r["trial"])
    assert by_case
    assert all(trials == {0, 1, 2} for trials in by_case.values())
    disc = [r for r in rows if r["stage"] == "discover"]
    assert {r["trial"] for r in disc} == {0, 1, 2}
    cases = cases_from_rows(rows, ARGUS / "fixtures")
    assert all(c.id.endswith(f"|{c.trial}") for c in cases)
    assert {c.trial for c in cases} == {0, 1, 2}


def test_resume_mid_repeat_continues_at_next_trial(fake_target: Target, tmp_path: Path) -> None:
    """Finish trial 0, then resume with --repeat 3; trials 1 and 2 fill in without rewriting 0."""
    store = _run(fake_target, tmp_path, ["ollama/good"], run_id="resume-k", repeat=1)
    trial0 = [r for r in store.rows() if r["trial"] == 0]
    assert trial0
    n0 = len(trial0)

    _run(fake_target, tmp_path, ["ollama/good"], run_id="resume-k", repeat=3)
    rows = store.rows()
    assert len([r for r in rows if r["trial"] == 0]) == n0
    assert {r["trial"] for r in rows} == {0, 1, 2}
    heal_cases = {r["case"] for r in rows if r["stage"] == "heal"}
    for case in heal_cases:
        assert {r["trial"] for r in rows if r["stage"] == "heal" and r["case"] == case} == {0, 1, 2}


def test_done_keys_include_trial_and_v0_is_trial_zero(tmp_path: Path) -> None:
    store = RunStore(tmp_path, "keys")
    store.dir.mkdir(parents=True, exist_ok=True)
    # v0 shape: no schema_version, no trial
    store.rows_path.write_text(
        '{"model":"m","fixture":"f","stage":"heal","case":"c1","outcome":"passed",'
        '"detail":{},"usage":{},"at":"2026-11-30T00:00:00+00:00"}\n'
        '{"model":"m","fixture":"f","stage":"heal","case":"c1","outcome":"passed",'
        '"detail":{},"usage":{},"at":"2026-12-01T00:00:00+00:00","trial":1,"schema_version":1}\n',
        encoding="utf-8",
    )
    assert store.done_keys() == {("m", "f", "heal", "c1", 0), ("m", "f", "heal", "c1", 1)}


def test_budget_stops_the_run(fake_target: Target, tmp_path: Path) -> None:
    tight = fake_target.model_copy(update={"budget_usd": 0.0025})
    store = _run(tight, tmp_path, ["ollama/good"])
    assert store.read_manifest()["status"].startswith("stopped")
    assert len(store.rows()) < 10


def test_report_calls_out_false_heals(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good", "ollama/sloppy"])
    rows = store.rows()
    md = render(store.read_manifest(), score_run(rows, ARGUS / "fixtures"), rows)
    assert "## False heals" in md
    assert "`ollama/sloppy` on shop-lite: b1-wrong-total/s-cart" in md
    assert "| `ollama/good` | pass | pass | pass |" in md
    assert "| `ollama/sloppy` | fail | fail | fail |" in md
    assert "## Reproduce" in md
