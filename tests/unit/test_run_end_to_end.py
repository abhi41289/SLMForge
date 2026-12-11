"""forge run + forge report end to end, with the fake bridge and the real fixture server."""

import json
import re
from collections import Counter
from pathlib import Path

import pytest
from typer.testing import CliRunner

from forge.bridge import BridgeClient
from forge.cases import cases_from_rows, summarize
from forge.cli import app
from forge.report.markdown import render
from forge.runner import CollectionMismatch, RepeatMismatch, RunConfig, Runner, _retarget_spec, resolve_repeat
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


def test_resume_executes_specs_the_header_already_stored(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good"])
    rows = store.rows()
    headers = [row for row in rows if row["stage"] == "generate" and row["case"] == "specs"]
    assert headers and isinstance(headers[0]["detail"].get("specs"), list)
    assert str(headers[0]["detail"].get("fixture_url", "")).startswith("http")
    kept = [row for row in rows if not (row["stage"] == "generate" and str(row["case"]).startswith("spec-"))]
    store.rows_path.write_text("".join(json.dumps(row) + "\n" for row in kept), encoding="utf-8")
    config = RunConfig(
        target=fake_target,
        target_dir=ARGUS,
        models=["ollama/good"],
        fixtures=["shop-lite"],
        stages=["discover", "generate", "heal"],
        store=store,
    )
    Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    again = store.rows()
    resumed = [
        row
        for row in again
        if row["stage"] == "generate" and str(row["case"]).startswith("spec-") and row["outcome"] == "passed"
    ]
    assert resumed
    assert sum(1 for row in again if row["stage"] == "generate" and row["case"] == "specs") == len(headers)


def _write_rows(store: RunStore, rows: list[dict]) -> None:  # type: ignore[type-arg]
    store.rows_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_resume_refuses_specs_with_no_fixture_address(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good"])
    saved_url = ""
    kept: list[dict] = []  # type: ignore[type-arg]
    for row in store.rows():
        if row["stage"] == "generate" and str(row["case"]).startswith("spec-"):
            continue
        detail = json.loads(json.dumps(row["detail"]))
        if row["stage"] == "generate" and row["case"] == "specs":
            detail.pop("fixture_url", None)
        if row["stage"] == "discover":
            discovery = detail.get("discovery")
            if isinstance(discovery, dict) and discovery.get("app_url"):
                saved_url = str(discovery.pop("app_url"))
        kept.append({**row, "detail": detail})
    _write_rows(store, kept)
    config = RunConfig(
        target=fake_target,
        target_dir=ARGUS,
        models=["ollama/good"],
        fixtures=["shop-lite"],
        stages=["discover", "generate"],
        store=store,
    )
    before = len(store.rows())
    with pytest.raises(CollectionMismatch, match="fixture URL"):
        Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    assert len(store.rows()) == before

    restored: list[dict] = []  # type: ignore[type-arg]
    for row in store.rows():
        detail = json.loads(json.dumps(row["detail"]))
        if row["stage"] == "discover" and saved_url:
            discovery = detail.get("discovery")
            if isinstance(discovery, dict):
                discovery["app_url"] = saved_url
        restored.append({**row, "detail": detail})
    _write_rows(store, restored)
    Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    resumed = [
        row
        for row in store.rows()
        if row["stage"] == "generate" and str(row["case"]).startswith("spec-") and row["outcome"] == "passed"
    ]
    assert resumed

    planned = [row for row in store.rows() if row["stage"] != "generate"]
    _write_rows(store, planned)
    Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    again = [
        row
        for row in store.rows()
        if row["stage"] == "generate" and str(row["case"]).startswith("spec-") and row["outcome"] == "passed"
    ]
    assert again


def test_resume_refuses_a_different_collection(fake_target: Target, tmp_path: Path) -> None:
    store = _run(fake_target, tmp_path, ["ollama/good"])
    config = RunConfig(
        target=fake_target,
        target_dir=ARGUS,
        models=["ollama/good"],
        fixtures=["shop-lite"],
        stages=["discover"],
        store=store,
    )
    manifest = json.loads(store.manifest_path.read_text(encoding="utf-8"))
    original_hash = manifest["fixtures"]["shop-lite"]["hash"]
    manifest["seed"] = 4
    store.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(CollectionMismatch, match="seed"):
        Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    manifest["seed"] = 0
    manifest["fixtures"]["shop-lite"]["hash"] = "0" * 64
    store.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(CollectionMismatch, match="shop-lite"):
        Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    manifest["fixtures"]["shop-lite"]["hash"] = original_hash
    manifest["target"]["pin"] = None
    store.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    unpinned = fake_target.model_copy(update={"pin": None})
    open_config = RunConfig(
        target=unpinned,
        target_dir=ARGUS,
        models=["ollama/good"],
        fixtures=["shop-lite"],
        stages=["discover"],
        store=store,
    )
    Runner(open_config, BridgeClient(unpinned.bridge, cwd=ROOT), log=lambda _: None)._refuse_incompatible_resume()
    with pytest.raises(CollectionMismatch, match="no pin"):
        Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None)._refuse_incompatible_resume()


def test_retarget_rewrites_only_navigation() -> None:
    spec = {
        "name": "cart",
        "start_url": "http://old:1/cart.html",
        "steps": [
            {"action": "goto", "target": "http://old:1/cart.html"},
            {"action": "click", "target": "#cart-total"},
        ],
        "assertions": [{"type": "text_contains", "target": "#cart-total", "expected": "see http://old:1/cart.html"}],
    }
    moved = _retarget_spec(spec, "http://old:1", "http://new:2")
    assert moved["start_url"] == "http://new:2/cart.html"
    assert moved["steps"][0]["target"] == "http://new:2/cart.html"
    assert moved["steps"][1]["target"] == "#cart-total"
    assert moved["assertions"][0]["expected"] == "see http://old:1/cart.html"
    longer = _retarget_spec(
        {"steps": [{"action": "goto", "target": "http://127.0.0.1:40001/page"}]},
        "http://127.0.0.1:4000",
        "http://127.0.0.1:9",
    )
    assert longer["steps"][0]["target"] == "http://127.0.0.1:40001/page"
    same = _retarget_spec(
        {"steps": [{"action": "goto", "target": "http://127.0.0.1:4000/cart"}]},
        "http://127.0.0.1:4000",
        "http://127.0.0.1:9",
    )
    assert same["steps"][0]["target"] == "http://127.0.0.1:9/cart"


def test_budget_stops_the_run(fake_target: Target, tmp_path: Path) -> None:
    tight = fake_target.model_copy(update={"budget_usd": 0.0025})
    store = _run(tight, tmp_path, ["ollama/good"])
    assert store.read_manifest()["status"].startswith("stopped")
    assert len(store.rows()) < 10


def test_repeat_three_resumes_the_missing_trial(fake_target: Target, tmp_path: Path) -> None:
    store = RunStore(tmp_path, "r-repeat")
    config = RunConfig(
        target=fake_target,
        target_dir=ARGUS,
        models=["ollama/good"],
        fixtures=["shop-lite"],
        stages=["discover", "generate", "heal"],
        store=store,
        repeat=3,
    )
    bridge = BridgeClient(fake_target.bridge, cwd=ROOT)
    Runner(config, bridge, log=lambda _: None).run()
    full = store.rows()
    assert store.read_manifest()["repeat"] == 3
    counts = Counter((row["model"], row["fixture"], row["stage"], row["case"]) for row in full)
    assert set(counts.values()) == {3}
    assert {row["trial"] for row in full} == {0, 1, 2}
    trimmed = [row for row in full if row["trial"] != 2]
    store.rows_path.write_text("".join(json.dumps(row) + "\n" for row in trimmed), encoding="utf-8")
    Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    again = store.rows()
    assert len(again) == len(full)
    assert sum(1 for row in again if row["trial"] == 0) == sum(1 for row in full if row["trial"] == 0)


def test_resume_keeps_or_refuses_the_stored_repeat(fake_target: Target, tmp_path: Path) -> None:
    store = RunStore(tmp_path, "r-repeat")
    Runner(
        RunConfig(
            target=fake_target,
            target_dir=ARGUS,
            models=["ollama/good"],
            fixtures=["shop-lite"],
            stages=["discover"],
            store=store,
            repeat=3,
        ),
        BridgeClient(fake_target.bridge, cwd=ROOT),
        log=lambda _: None,
    ).run()
    assert resolve_repeat(store, None) == 3
    try:
        resolve_repeat(store, 1)
    except RepeatMismatch as exc:
        assert "repeat 3" in str(exc)
    else:
        raise AssertionError("a different repeat was accepted")
    result = CliRunner().invoke(
        app,
        [
            "run",
            str(ARGUS),
            "--models",
            "ollama/good",
            "--fixtures",
            "shop-lite",
            "--resume",
            "r-repeat",
            "--repeat",
            "1",
            "--results",
            str(tmp_path),
        ],
    )
    assert result.exit_code != 0
    plain = re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert "repeat 3" in plain


def test_score_run_averages_every_discovery_trial() -> None:
    found = [
        {"name": "Sign in", "description": "login", "steps": []},
        {"name": "Browse catalogue", "description": "catalogue", "steps": []},
        {"name": "View cart total", "description": "cart", "steps": []},
        {"name": "Checkout", "description": "checkout", "steps": []},
    ]

    def row(trial: int, flows: list[dict[str, object]]) -> dict[str, object]:
        return {
            "model": "m",
            "fixture": "shop-lite",
            "stage": "discover",
            "case": "flows",
            "trial": trial,
            "outcome": "ok",
            "detail": {"flows": flows},
            "usage": {},
        }

    scores = score_run([row(0, found), row(1, [])], ARGUS / "fixtures")
    assert scores["m"].metrics()["flow_recall"] == 0.5


def test_score_run_does_not_count_heal_repeats_as_extra_bugs() -> None:
    def row(trial: int, status: str) -> dict[str, object]:
        return {
            "model": "m",
            "fixture": "shop-lite",
            "stage": "heal",
            "case": "b1/s-cart",
            "trial": trial,
            "outcome": status,
            "detail": {"variant": "b1", "spec_id": "s-cart", "kind": "bug"},
            "usage": {},
        }

    heal = score_run([row(0, "failed"), row(1, "passed")], ARGUS / "fixtures")["m"].heal["shop-lite"]
    assert heal.bug_cases == 1
    assert heal.false_heal_rate == 0.5
    assert heal.false_heals == ("b1/s-cart",)


def test_crash_sets_error_rate_and_leaves_false_heal_unchanged(fake_target: Target, tmp_path: Path) -> None:
    good = _run(fake_target, tmp_path, ["ollama/good"], run_id="good")
    crashed = _run(fake_target, tmp_path, ["ollama/good-crash"], run_id="crash")
    good_cases = cases_from_rows(good.rows(), ARGUS / "fixtures")
    crash_cases = cases_from_rows(crashed.rows(), ARGUS / "fixtures")
    assert summarize(good_cases)["false_heal_rate"] == summarize(crash_cases)["false_heal_rate"] == 0.0
    assert summarize(crash_cases)["error_rate"] > 0
    assert any(row["outcome"] == "error" and row["case"] == "b1-wrong-total/s-cart" for row in crashed.rows())


def test_recommend_withholds_a_verdict_on_thin_evidence(fake_target: Target, tmp_path: Path) -> None:
    _run(fake_target, tmp_path, ["ollama/good"], run_id="r1")
    result = CliRunner().invoke(app, ["recommend", str(ARGUS), "--run", "r1", "--results", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert "insufficient evidence" in result.output
    assert "need 5 repeats" in result.output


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
