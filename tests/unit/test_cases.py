"""Eval cases: per-case outcome scores, and parity with the existing run scoring."""

from pathlib import Path

import pytest

from forge.bridge import BridgeClient
from forge.cases import BUG_CATCH, HEAL_SUCCESS, SPEC_EXECUTABILITY, cases_from_rows, load_run_cases, summarize
from forge.runner import RunConfig, Runner
from forge.scoring import score_run
from forge.store import RunStore
from forge.targets import Target
from tests.conftest import ARGUS, ROOT


@pytest.fixture
def store(fake_target: Target, tmp_path: Path) -> RunStore:
    s = RunStore(tmp_path, "r1")
    config = RunConfig(
        target=fake_target,
        target_dir=ARGUS,
        models=["ollama/good", "ollama/sloppy"],
        fixtures=["shop-lite"],
        stages=["discover", "generate", "heal"],
        store=s,
    )
    Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    return s


def test_summary_matches_run_scoring(store: RunStore) -> None:
    """Parity: frameworks must show the same numbers as the original scoring."""
    rows = store.rows()
    scores = score_run(rows, ARGUS / "fixtures")
    for model in ("ollama/good", "ollama/sloppy"):
        cases = [c for c in cases_from_rows(rows, ARGUS / "fixtures") if c.model == model]
        summary, legacy = summarize(cases), scores[model].metrics()
        assert summary["discovery_coverage"] == pytest.approx(legacy["flow_recall"])
        assert summary[SPEC_EXECUTABILITY] == pytest.approx(legacy["healthy_pass_rate"])
        assert summary[HEAL_SUCCESS] == pytest.approx(legacy["heal_success_rate"])
        assert summary["false_heal_rate"] == pytest.approx(legacy["false_heal_rate"])


def test_false_heals_are_named_in_the_reason(store: RunStore) -> None:
    cases = cases_from_rows(store.rows(), ARGUS / "fixtures")
    hidden = [c for c in cases if c.model == "ollama/sloppy" and c.metric == BUG_CATCH and not c.passed]
    assert {c.case for c in hidden} == {
        "b1-wrong-total/s-cart",
        "b2-checkout-broken/s-checkout",
        "b3-payment-failed/s-checkout",
    }
    assert all(c.reason.startswith("FALSE HEAL") for c in hidden)


def test_invalid_spec_reason_lists_problems(store: RunStore) -> None:
    cases = cases_from_rows(store.rows(), ARGUS / "fixtures")
    invalid = [c for c in cases if c.outcome == "invalid"]
    assert invalid and all(c.reason.startswith("not runnable:") and c.score == 0.0 for c in invalid)


def test_error_rows_fail_but_are_not_false_heals() -> None:
    rows = [
        {
            "model": "m",
            "fixture": "shop-lite",
            "stage": "heal",
            "case": "b1-wrong-total/s-cart",
            "outcome": "error",
            "detail": {"kind": "bug", "variant": "b1-wrong-total", "spec_id": "s-cart", "error": "boom"},
        },
        {
            "model": "m",
            "fixture": "shop-lite",
            "stage": "heal",
            "case": "b2-checkout-broken/s-checkout",
            "outcome": "failed",
            "detail": {"kind": "bug", "variant": "b2-checkout-broken", "spec_id": "s-checkout"},
        },
    ]
    cases = cases_from_rows(rows, ARGUS / "fixtures")
    assert not cases[0].passed and cases[0].reason == "error: boom"
    summary = summarize(cases)
    # Crash is kept out of the false-heal denominator; the caught bug keeps the rate at 0.
    assert summary["false_heal_rate"] == 0.0
    assert summary["error_rate"] == 0.5
    assert summary[BUG_CATCH] == 1.0


def test_crash_model_run_raises_error_rate_not_false_heals(fake_target: Target, tmp_path: Path) -> None:
    """Fake-bridge 'crash' model: heal exits non-zero → error_rate > 0, false_heal unchanged."""
    store = RunStore(tmp_path, "crash")
    config = RunConfig(
        target=fake_target,
        target_dir=ARGUS,
        models=["ollama/good", "ollama/crash"],
        fixtures=["shop-lite"],
        stages=["heal"],
        store=store,
    )
    Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    rows = store.rows()
    good = summarize(cases_from_rows([r for r in rows if r["model"] == "ollama/good"], ARGUS / "fixtures"))
    crash = summarize(cases_from_rows([r for r in rows if r["model"] == "ollama/crash"], ARGUS / "fixtures"))
    assert good.get("error_rate", 0.0) == 0.0
    assert good["false_heal_rate"] == 0.0
    assert crash["error_rate"] == 1.0
    assert "false_heal_rate" not in crash  # every heal row was an error, excluded from the rate


def test_load_run_cases_uses_target_thresholds(store: RunStore) -> None:
    cases = load_run_cases(store.dir, ARGUS)
    disc = {c.model: c for c in cases if c.stage == "discover"}
    assert disc["ollama/good"].passed and not disc["ollama/sloppy"].passed
