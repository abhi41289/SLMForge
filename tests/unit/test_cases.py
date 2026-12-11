"""Eval cases: per-case outcome scores, and parity with the existing run scoring."""

from pathlib import Path

import pytest

from forge.bridge import BridgeClient
from forge.cases import (
    BUG_CATCH,
    HEAL_SUCCESS,
    SPEC_EXECUTABILITY,
    cases_from_rows,
    generation_call_seconds,
    load_run_cases,
    summarize,
)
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
        }
    ]
    cases = cases_from_rows(rows, ARGUS / "fixtures")
    assert not cases[0].passed and cases[0].reason == "error: boom"
    summary = summarize(cases)
    assert summary["false_heal_rate"] == 0.0
    assert summary["error_rate"] == 1.0


def test_generation_error_counts_and_a_successful_header_does_not() -> None:
    discover = {
        "model": "m",
        "fixture": "shop-lite",
        "stage": "discover",
        "case": "flows",
        "trial": 0,
        "outcome": "ok",
        "detail": {"flows": [{"name": "Sign in", "description": "login", "steps": []}]},
        "usage": {},
    }
    crashed = {
        "model": "m",
        "fixture": "shop-lite",
        "stage": "generate",
        "case": "specs",
        "trial": 0,
        "outcome": "error",
        "detail": {"error": "boom"},
        "usage": {"seconds": 800},
    }
    cases = cases_from_rows([discover, crashed], ARGUS / "fixtures")
    assert summarize(cases)["error_rate"] == pytest.approx(0.5)
    header = {**crashed, "outcome": "ok", "detail": {"count": 1}}
    spec = {
        "model": "m",
        "fixture": "shop-lite",
        "stage": "generate",
        "case": "spec-000",
        "trial": 0,
        "outcome": "passed",
        "detail": {"spec": {"name": "cart", "steps": [{"action": "goto", "target": "/cart"}], "assertions": []}},
        "usage": {"seconds": 1},
    }
    generated = cases_from_rows([header, spec], ARGUS / "fixtures")
    assert [c.case for c in generated] == ["spec-000"]
    omitted = {**header, "detail": {}}
    assert [c.case for c in cases_from_rows([omitted, spec], ARGUS / "fixtures")] == ["spec-000"]


def test_an_empty_generation_is_a_failed_case() -> None:
    row = {
        "model": "m",
        "fixture": "shop-lite",
        "stage": "generate",
        "case": "specs",
        "trial": 0,
        "outcome": "ok",
        "detail": {"count": 0},
        "usage": {"seconds": 1},
    }
    cases = cases_from_rows([row], ARGUS / "fixtures")
    assert len(cases) == 1
    assert cases[0].case == "specs"
    assert cases[0].passed is False and cases[0].score == 0.0
    assert "no specs" in cases[0].reason


def test_generation_seconds_keep_the_latest_attempt() -> None:
    base = {"model": "m", "fixture": "shop", "stage": "generate", "case": "specs", "trial": 0}
    calls = generation_call_seconds(
        [
            {**base, "outcome": "error", "usage": {"seconds": 0}},
            {**base, "outcome": "error", "usage": {"seconds": 12.5}},
        ]
    )
    assert calls[("m", "generate")] == [12.5]


def test_load_run_cases_uses_target_thresholds(store: RunStore) -> None:
    cases = load_run_cases(store.dir, ARGUS)
    disc = {c.model: c for c in cases if c.stage == "discover"}
    assert disc["ollama/good"].passed and not disc["ollama/sloppy"].passed
