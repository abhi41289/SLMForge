"""P3b-2: aggregate rates, Wilson CIs, pass^k, tails."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from forge.aggregate import DEFAULT_MIN_CASES, aggregate, aggregate_for, false_heal_aggregate
from forge.cases import BUG_CATCH, HEAL_SUCCESS, EvalCase
from forge.stats import pass_hat_k, wilson_interval


def _case(
    *,
    model: str = "m",
    fixture: str = "shop-lite",
    stage: str = "heal",
    case: str = "c1/s-login",
    metric: str = HEAL_SUCCESS,
    score: float = 1.0,
    passed: bool = True,
    outcome: str = "passed",
    trial: int = 0,
    seconds: float = 1.0,
    tokens: float = 10.0,
) -> EvalCase:
    return EvalCase(
        id=f"{model}|{fixture}|{stage}|{case}|{trial}",
        model=model,
        fixture=fixture,
        stage=stage,
        case=case,
        outcome=outcome,
        metric=metric,
        score=score,
        passed=passed,
        reason="ok",
        input="in",
        output="out",
        expected="exp",
        usage={"seconds": seconds, "input_tokens": tokens, "output_tokens": 0.0},
        trial=trial,
    )


def test_wilson_hand_computed_fixtures() -> None:
    assert wilson_interval(0, 12)[1] == pytest.approx(0.2425, abs=1e-4)
    assert wilson_interval(0, 30)[1] == pytest.approx(0.1135, abs=1e-4)


def test_zero_of_twelve_false_heals_matches_wilson() -> None:
    cases = [
        _case(
            case=f"b{i}/s-cart",
            metric=BUG_CATCH,
            score=1.0,
            passed=True,
            outcome="failed",  # bug still caught
        )
        for i in range(12)
    ]
    cell = aggregate_for(cases, "m", "heal", BUG_CATCH, min_cases=30)
    assert cell is not None
    assert cell.n_cases == 12
    assert cell.rate == 1.0
    assert cell.evidence == "insufficient"
    fh = false_heal_aggregate(cases, "m", min_cases=30)
    assert fh is not None
    assert fh.rate == 0.0
    assert fh.ci_low == 0.0
    assert fh.ci_high == pytest.approx(0.2425, abs=1e-4)
    assert fh.evidence == "insufficient"


def test_zero_of_thirty_evidence_ok() -> None:
    cases = [_case(case=f"b{i}/s-cart", metric=BUG_CATCH, score=1.0, passed=True, outcome="failed") for i in range(30)]
    fh = false_heal_aggregate(cases, "m", min_cases=DEFAULT_MIN_CASES)
    assert fh is not None
    assert fh.n_cases == 30
    assert fh.ci_high == pytest.approx(0.1135, abs=1e-4)
    assert fh.evidence == "ok"


def test_pass_hat_3_on_known_table() -> None:
    # Same shape as test_stats: a always ok; b fails once; c mixed — over 5 trials.
    # For k=3 we need ≥3 trials each.
    cases: list[EvalCase] = []
    for trial in range(5):
        cases.append(_case(case="a", trial=trial, score=1.0, passed=True, outcome="passed"))
    for trial, ok in enumerate([True, True, True, True, False]):
        cases.append(
            _case(
                case="b",
                trial=trial,
                score=1.0 if ok else 0.0,
                passed=ok,
                outcome="passed" if ok else "failed",
            )
        )
    for trial, ok in enumerate([True, False, True, False, True]):
        cases.append(
            _case(
                case="c",
                trial=trial,
                score=1.0 if ok else 0.0,
                passed=ok,
                outcome="passed" if ok else "failed",
            )
        )
    cell = aggregate_for(cases, "m", "heal", HEAL_SUCCESS, k=5, min_cases=1)
    assert cell is not None
    assert cell.n_cases == 3
    assert cell.n_trials == 5
    # k=5: only "a" succeeds in all trials → 1/3; k=3 would be 2/3 (a and b).
    assert cell.pass_hat_k == pytest.approx(1 / 3)
    assert cell.any_fail_over_k is True
    flags = [(f"{c.fixture}|{c.case}", c.passed) for c in cases]
    assert pass_hat_k(flags, 5) == pytest.approx(1 / 3)
    assert pass_hat_k(flags, 3) == pytest.approx(2 / 3)


def test_trials_do_not_inflate_n_cases() -> None:
    cases = [
        _case(case="c1/s-login", trial=0, score=1.0),
        _case(case="c1/s-login", trial=1, score=1.0),
        _case(case="c1/s-login", trial=2, score=0.0, passed=False, outcome="failed"),
        _case(case="c2/s-cart", trial=0, score=1.0),
        _case(case="c2/s-cart", trial=1, score=1.0),
        _case(case="c2/s-cart", trial=2, score=1.0),
    ]
    cell = aggregate_for(cases, "m", "heal", HEAL_SUCCESS, k=3, min_cases=1)
    assert cell is not None
    assert cell.n_cases == 2
    assert cell.n_trials == 3
    assert cell.pass_hat_k == pytest.approx(0.5)


def test_errors_excluded_from_rate_but_in_error_rate() -> None:
    cases = [
        _case(case="b1/s-cart", metric=BUG_CATCH, score=1.0, passed=True, outcome="failed"),
        _case(
            case="b2/s-cart",
            metric=BUG_CATCH,
            score=0.0,
            passed=False,
            outcome="error",
        ),
    ]
    cell = aggregate_for(cases, "m", "heal", BUG_CATCH, min_cases=1)
    assert cell is not None
    assert cell.n_cases == 1
    assert cell.rate == 1.0
    assert cell.error_rate == 0.5


def test_worst_fixture_and_p95() -> None:
    cases = [
        _case(fixture="shop-lite", case="a", score=1.0, seconds=1.0, tokens=10),
        _case(fixture="shop-lite", case="b", score=1.0, seconds=1.0, tokens=10),
        _case(fixture="todomvc", case="a", score=0.0, passed=False, outcome="failed", seconds=50.0, tokens=100),
    ]
    cell = aggregate_for(cases, "m", "heal", HEAL_SUCCESS, min_cases=1)
    assert cell is not None
    assert cell.worst_fixture == "todomvc"
    assert cell.worst_fixture_value == 0.0
    assert cell.p95_latency_s == 50.0
    assert cell.p95_tokens == 100.0


def test_aggregate_groups_by_model_stage_metric() -> None:
    cases = [
        _case(model="good", metric=HEAL_SUCCESS, case="c1/x"),
        _case(model="sloppy", metric=BUG_CATCH, case="b1/x", score=0.0, passed=False, outcome="passed"),
    ]
    rows = aggregate(cases, min_cases=1)
    assert {(r.model, r.metric) for r in rows} == {("good", HEAL_SUCCESS), ("sloppy", BUG_CATCH)}


@given(st.lists(st.booleans(), min_size=1, max_size=40))
def test_ci_brackets_rate(flags: list[bool]) -> None:
    cases = [
        _case(
            case=f"c{i}",
            score=1.0 if ok else 0.0,
            passed=ok,
            outcome="passed" if ok else "failed",
        )
        for i, ok in enumerate(flags)
    ]
    cell = aggregate_for(cases, "m", "heal", HEAL_SUCCESS, min_cases=1)
    assert cell is not None
    assert cell.ci_low <= cell.rate + 1e-9
    # rate is mean score; ci is on all-trials-ok Bernoulli — for single trial they match.
    assert cell.ci_low <= (cell.ci_high + 1e-9)
    assert 0.0 <= cell.ci_low <= cell.ci_high <= 1.0
