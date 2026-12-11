"""Aggregates: CIs on distinct cases, errors kept out of rates, tails, evidence labels."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from forge.aggregate_v2 import aggregate_calls, aggregate_cases, aggregate_metric, evidence_for
from forge.bridge import BridgeClient
from forge.cases import BUG_CATCH, DISCOVERY_COVERAGE, HEAL_SUCCESS, SPEC_EXECUTABILITY, EvalCase, cases_from_rows
from forge.runner import RunConfig, Runner
from forge.scoring import latest_rows
from forge.stats import wilson_interval, wilson_interval_p
from forge.store import RunStore
from forge.targets import Target
from tests.conftest import ARGUS, ROOT


def case(
    case_id: str,
    passed: bool,
    *,
    metric: str = BUG_CATCH,
    outcome: str | None = None,
    trial: int = 0,
    fixture: str = "fx",
    model: str = "m",
    usage: dict[str, float] | None = None,
) -> EvalCase:
    if outcome is None:
        outcome = ("failed" if passed else "passed") if metric == BUG_CATCH else ("passed" if passed else "failed")
    return EvalCase(
        id=f"{model}|{fixture}|heal|{case_id}",
        model=model,
        fixture=fixture,
        stage="heal",
        case=case_id,
        outcome=outcome,
        metric=metric,
        score=1.0 if passed else 0.0,
        passed=passed,
        reason="",
        input="",
        output="",
        expected="",
        usage=usage or {},
        trial=trial,
    )


# --- Wilson reference values (docs/roadmap.md P3b-2 "done when") ---------------------------


@pytest.mark.parametrize(("n", "upper"), [(3, 0.5615), (12, 0.2425), (30, 0.1135), (60, 0.0602)])
def test_zero_failures_upper_bound(n: int, upper: float) -> None:
    agg = aggregate_metric([case(f"c{i}", True) for i in range(n)], "m", BUG_CATCH, {BUG_CATCH: 30})
    fh = agg.failure_ci
    assert agg.failure_rate == 0.0
    assert fh is not None and fh[0] == pytest.approx(0.0, abs=1e-9) and fh[1] == pytest.approx(upper, abs=1e-4)


def test_wilson_p_matches_integer_form() -> None:
    for s, n in [(0, 5), (3, 7), (7, 7), (12, 30)]:
        assert wilson_interval_p(s / n, n) == pytest.approx(wilson_interval(s, n))
    assert wilson_interval_p(0.5, 0) == (0.0, 1.0)


@given(st.floats(min_value=0, max_value=1), st.integers(min_value=1, max_value=500))
def test_interval_contains_the_rate(p: float, n: int) -> None:
    low, high = wilson_interval_p(p, n)
    assert 0.0 <= low <= p + 1e-12 and p - 1e-12 <= high <= 1.0


# --- Rule 1: errors are not answers -------------------------------------------------------


def test_errors_leave_the_false_heal_denominator() -> None:
    cases = [case("b1", True), case("b2", False), case("b3", False, outcome="error")]
    agg = aggregate_metric(cases, "m", BUG_CATCH)
    assert (agg.n_trials, agg.n_errors, agg.n_cases) == (2, 1, 2)
    assert agg.rate == 0.5 and agg.failure_rate == 0.5
    assert agg.error_rate == pytest.approx(1 / 3)
    assert agg.any_fail_cases == ("fx/b2",)  # the false heal, not the crash


# --- Rule 2: no data is not zero ----------------------------------------------------------


def test_no_scored_cases_gives_none_not_zero() -> None:
    agg = aggregate_metric([case("b1", False, outcome="error")], "m", BUG_CATCH)
    assert agg.rate is None and agg.ci_low is None and agg.failure_ci is None
    assert agg.evidence == "none" and agg.evidence_label == "no data"
    assert agg.error_rate == 1.0
    empty = aggregate_metric([], "m", HEAL_SUCCESS)
    assert empty.rate is None and empty.pass_hat_k is None and empty.error_rate == 0.0


# --- Rule 3: pooled headline, per-fixture tail --------------------------------------------


def test_pooled_rate_and_worst_fixture() -> None:
    cases = [case(f"a{i}", True, metric=HEAL_SUCCESS, fixture="a") for i in range(9)]
    cases += [case("b0", False, metric=HEAL_SUCCESS, fixture="b")]
    agg = aggregate_metric(cases, "m", HEAL_SUCCESS)
    assert agg.rate == 0.9  # pooled; the per-fixture mean would be 0.5
    assert (agg.worst_fixture, agg.worst_fixture_rate) == ("b", 0.0)


# --- Rule 4: distinct cases set n; trials feed pass^k -------------------------------------


def test_repeats_do_not_add_cases_and_pass_hat_k() -> None:
    table = {"c1": [True, True, True], "c2": [True, False, True], "c3": [True, True, True]}
    cases = [case(cid, ok, metric=HEAL_SUCCESS, trial=t) for cid, runs in table.items() for t, ok in enumerate(runs)]
    agg = aggregate_metric(cases, "m", HEAL_SUCCESS)
    assert (agg.n_cases, agg.n_trials, agg.k) == (3, 9, 3)
    assert agg.rate == pytest.approx(8 / 9)
    assert (agg.ci_low, agg.ci_high) == pytest.approx(wilson_interval_p(8 / 9, 3))
    assert agg.pass_hat_k == pytest.approx(2 / 3)
    assert agg.any_fail_cases == ("fx/c2",)


def test_error_trial_breaks_pass_hat_k_but_not_the_rate() -> None:
    cases = [
        case("c1", True, metric=HEAL_SUCCESS, trial=0),
        case("c1", False, metric=HEAL_SUCCESS, trial=1, outcome="error"),
    ]
    agg = aggregate_metric(cases, "m", HEAL_SUCCESS)
    assert agg.rate == 1.0 and agg.pass_hat_k == 0.0


def test_pass_hat_k_uses_trial_order_not_input_order() -> None:
    cases = [
        case("c1", True, metric=HEAL_SUCCESS, trial=1),
        case("c1", False, metric=HEAL_SUCCESS, trial=0),
    ]
    assert aggregate_metric(cases, "m", HEAL_SUCCESS).pass_hat_k == 0.0


# --- Evidence -----------------------------------------------------------------------------


def test_evidence_labels() -> None:
    assert evidence_for(0, 30) == "none"
    assert evidence_for(12, 30) == "insufficient"
    assert evidence_for(30, 30) == "ok"
    assert evidence_for(3, None) == "unchecked"
    few = aggregate_metric([case(f"c{i}", True) for i in range(12)], "m", BUG_CATCH)
    assert few.evidence_label == "insufficient evidence (n=12 < 30)"
    disc = aggregate_metric([case("flows", True, metric=DISCOVERY_COVERAGE, outcome="ok")], "m", DISCOVERY_COVERAGE)
    assert disc.evidence == "unchecked" and disc.stage == "discover" and disc.evidence_label == "n=1, no minimum set"
    enough = aggregate_metric([case(f"c{i}", True) for i in range(30)], "m", BUG_CATCH)
    assert enough.evidence_label == "n=30"


# --- Cost per success ---------------------------------------------------------------------


def test_tokens_and_cost_per_success_count_failed_attempts() -> None:
    u = {"input_tokens": 100, "output_tokens": 50, "cost_usd": 0.01}
    cases = [
        case("c1", True, metric=HEAL_SUCCESS, usage=u),
        case("c2", False, metric=HEAL_SUCCESS, usage=u),
    ]
    agg = aggregate_metric(cases, "m", HEAL_SUCCESS)
    assert agg.tokens_per_success == 300 and agg.cost_per_success == pytest.approx(0.02)
    none = aggregate_metric([case("c2", False, metric=HEAL_SUCCESS, usage=u)], "m", HEAL_SUCCESS)
    assert none.tokens_per_success is None and none.cost_per_success is None


# --- Call-level aggregates from rows -------------------------------------------------------


def row(stage: str, case_id: str, outcome: str, seconds: float, trial: int = 0, tokens: int = 10) -> dict[str, Any]:
    return {
        "model": "m",
        "fixture": "fx",
        "stage": stage,
        "case": case_id,
        "trial": trial,
        "outcome": outcome,
        "detail": {},
        "usage": {"input_tokens": tokens, "output_tokens": 0, "cost_usd": 0.0, "seconds": seconds},
    }


def test_call_aggregates_count_the_generate_header_and_skip_error_latency() -> None:
    rows = [
        row("generate", "specs", "error", 0.0, tokens=0),
        row("generate", "spec-000", "passed", 2.0),
        row("generate", "spec-001", "failed", 4.0),
        row("heal", "v/s", "passed", 9.0),
    ]
    calls = aggregate_calls(rows)
    gen = calls[("m", "generate")]
    assert (gen.n_rows, gen.n_errors) == (3, 1) and gen.error_rate == pytest.approx(1 / 3)
    assert (gen.p50_latency_s, gen.p95_latency_s) == (2.0, 4.0)
    assert gen.tokens_total == 20 and gen.p95_tokens == 10
    assert calls[("m", "heal")].p95_latency_s == 9.0


def test_call_aggregates_use_the_last_retry_and_keep_trials_apart() -> None:
    rows = [
        row("heal", "v/s", "error", 0.0),
        row("heal", "v/s", "passed", 3.0),  # retry of trial 0
        row("heal", "v/s", "passed", 5.0, trial=1),
    ]
    heal = aggregate_calls(rows)[("m", "heal")]
    assert (heal.n_rows, heal.n_errors, heal.p95_latency_s) == (2, 0, 5.0)


def test_all_error_stage_has_no_latency() -> None:
    gen = aggregate_calls([row("generate", "specs", "error", 0.0)])[("m", "generate")]
    assert gen.p50_latency_s is None and gen.p95_tokens is None and gen.error_rate == 1.0


def test_latest_rows_keeps_trials_apart() -> None:
    rows = [row("heal", "v/s", "passed", 1.0, trial=t) for t in range(3)]
    assert len(latest_rows(rows)) == 3


# --- End to end with the fake bridge ------------------------------------------------------


def test_fake_run_aggregates(fake_target: Target, tmp_path: Path) -> None:
    store = RunStore(tmp_path, "r1")
    config = RunConfig(
        target=fake_target,
        target_dir=ARGUS,
        models=["ollama/good", "ollama/sloppy"],
        fixtures=["shop-lite"],
        stages=["discover", "generate", "heal"],
        store=store,
    )
    Runner(config, BridgeClient(fake_target.bridge, cwd=ROOT), log=lambda _: None).run()
    rows = store.rows()
    aggs = aggregate_cases(cases_from_rows(rows, ARGUS / "fixtures"))

    good, sloppy = aggs[("ollama/good", BUG_CATCH)], aggs[("ollama/sloppy", BUG_CATCH)]
    assert good.failure_rate == 0.0 and good.evidence == "insufficient" and good.n_cases == 3
    assert sloppy.failure_rate == 1.0 and len(sloppy.any_fail_cases) == 3
    assert aggs[("ollama/good", HEAL_SUCCESS)].rate == 1.0
    assert aggs[("ollama/sloppy", SPEC_EXECUTABILITY)].rate == 0.5
    assert list(aggs)[0] == ("ollama/good", DISCOVERY_COVERAGE)  # ordered by model, then metric

    calls = aggregate_calls(rows)
    assert calls[("ollama/good", "generate")].n_rows == 2  # header + one spec
    assert all(c.error_rate == 0.0 for c in calls.values())


# --- Review follow-ups --------------------------------------------------------------------


def test_case_identity_is_a_tuple_not_a_joined_string() -> None:
    cases = [
        case("b/c/s", True, metric=HEAL_SUCCESS, fixture="a"),
        case("c/s", True, metric=HEAL_SUCCESS, fixture="a/b"),
    ]
    agg = aggregate_metric(cases, "m", HEAL_SUCCESS)
    assert (agg.n_cases, agg.k) == (2, 1)


def test_invalid_rows_are_not_call_latency_samples() -> None:
    rows = [row("generate", "specs", "ok", 10.0)]
    rows += [row("generate", f"spec-{i:03d}", "invalid", 0.0, tokens=0) for i in range(20)]
    gen = aggregate_calls(rows)[("m", "generate")]
    assert (gen.p50_latency_s, gen.p95_latency_s, gen.p95_tokens) == (10.0, 10.0, 10)
    assert gen.n_rows == 21 and gen.error_rate == 0.0


def test_generate_call_usage_counts_toward_cost_per_success() -> None:
    header = row("generate", "specs", "ok", 5.0, tokens=1000)
    header["usage"]["cost_usd"] = 0.5
    spec = case("spec-000", True, metric=SPEC_EXECUTABILITY, fixture="fx")
    aggs = aggregate_cases([spec], rows=[header])
    agg = aggs[("m", SPEC_EXECUTABILITY)]
    assert agg.tokens_per_success == 1000 and agg.cost_per_success == pytest.approx(0.5)
    assert aggregate_cases([spec])[("m", SPEC_EXECUTABILITY)].tokens_per_success == 0


def test_zero_specs_written_is_no_data_not_missing() -> None:
    header = row("generate", "specs", "ok", 5.0)
    agg = aggregate_cases([], rows=[header])[("m", SPEC_EXECUTABILITY)]
    assert agg.rate is None and agg.evidence == "none"


def test_pass_hat_k_is_undefined_for_generated_specs() -> None:
    cases = [case("spec-000", True, metric=SPEC_EXECUTABILITY, trial=t) for t in range(3)]
    agg = aggregate_metric(cases, "m", SPEC_EXECUTABILITY)
    assert agg.pass_hat_k is None
    assert (agg.n_cases, agg.k) == (3, 1)  # same position in 3 trials = 3 different specs
