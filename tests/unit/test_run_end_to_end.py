"""forge run + forge report end to end, with the fake bridge and the real fixture server."""

from pathlib import Path

import pytest

from forge.bridge import BridgeClient
from forge.report.markdown import render
from forge.runner import RunConfig, Runner
from forge.scoring import score_run
from forge.store import RunStore
from forge.targets import Target
from tests.conftest import ARGUS, ROOT


def _run(target: Target, tmp_path: Path, models: list[str], run_id: str = "r1") -> RunStore:
    store = RunStore(tmp_path, run_id)
    config = RunConfig(
        target=target,
        target_dir=ARGUS,
        models=models,
        fixtures=["shop-lite"],
        stages=["discover", "generate", "heal"],
        store=store,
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
    assert "machine" in m and m["spent_usd"] > 0
    row = store.rows()[0]
    assert row["schema_version"] == 1
    assert row["trial"] == 0


def test_resume_skips_finished_cases(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good"])
    before = len(store.rows())
    _run(fake_target, tmp_path, ["ollama/good"])
    assert len(store.rows()) == before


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


def test_resume_carries_spend_forward(fake_target: Target, tmp_path: Path) -> None:
    tight = fake_target.model_copy(update={"budget_usd": 0.0025})
    store = _run(tight, tmp_path, ["ollama/good"])
    spent, rows = store.read_manifest()["spent_usd"], len(store.rows())
    assert spent >= 0.0025
    _run(tight, tmp_path, ["ollama/good"])  # resume: budget already used, so no new calls
    assert len(store.rows()) == rows
    assert store.read_manifest()["spent_usd"] == spent


def test_interrupted_run_keeps_spend(fake_target: Target, tmp_path: Path) -> None:
    store = RunStore(tmp_path, "r1")
    config = RunConfig(
        target=fake_target,
        target_dir=ARGUS,
        models=["ollama/good"],
        fixtures=["shop-lite"],
        stages=["discover", "generate", "heal"],
        store=store,
    )
    calls = 0

    def log(_: str) -> None:
        nonlocal calls
        calls += 1
        if calls == 3:  # after the paid discover call, before the run finishes
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=log).run()
    manifest = store.read_manifest()
    assert "finished_at" not in manifest or manifest.get("finished_at") is None
    assert (manifest.get("spent_usd") or 0) > 0
