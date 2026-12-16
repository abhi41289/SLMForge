"""Aggregates and the qualify verdict. Hand-checked Wilson bounds and pass^k."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from forge.aggregate import aggregate, evidence_notes, format_verdict, qualifies
from forge.cases import BUG_CATCH, DISCOVERY_COVERAGE, HEAL_SUCCESS, SPEC_EXECUTABILITY, EvalCase
from forge.stats import wilson_interval


def _case(**overrides: object) -> EvalCase:
    data: dict[str, object] = {
        "id": "m|shop|heal|b/s|0",
        "model": "m",
        "fixture": "shop",
        "stage": "heal",
        "case": "b/s",
        "trial": 0,
        "outcome": "failed",
        "metric": BUG_CATCH,
        "score": 1.0,
        "passed": True,
        "reason": "",
        "input": "",
        "output": "",
        "expected": "",
        "usage": {"seconds": 1.0, "input_tokens": 10.0, "output_tokens": 5.0},
    }
    data.update(overrides)
    data["id"] = "|".join(
        [str(data["model"]), str(data["fixture"]), str(data["stage"]), str(data["case"]), str(data["trial"])]
    )
    return EvalCase(**data)  # type: ignore[arg-type]


def test_wilson_upper_bounds_match_the_roadmap() -> None:
    assert wilson_interval(0, 12)[1] == pytest.approx(0.2425, abs=1e-4)
    assert wilson_interval(0, 30)[1] == pytest.approx(0.1135, abs=1e-4)
    misses = [_case(case=f"b{i}/s", fixture=f"f{i}", passed=False, score=0.0, outcome="passed") for i in range(12)]
    row = aggregate(misses, repeat=1, min_cases={"bug_catch": 30})[0]
    assert row.n_cases == 12 and row.rate == 0.0
    assert row.ci_high == pytest.approx(0.2425, abs=1e-4)
    assert row.evidence == "insufficient"
    wider = aggregate(
        [_case(case=f"b{i}/s", passed=False, score=0.0, outcome="passed") for i in range(30)],
        repeat=1,
        min_cases={"bug_catch": 30},
    )[0]
    assert wider.ci_high == pytest.approx(0.1135, abs=1e-4)
    assert wider.evidence == "ok"


def test_pass_hat_3_on_a_known_table() -> None:
    cases: list[EvalCase] = []
    table = {"a": [True, True, True], "b": [True, True, True], "c": [True, False, True]}
    for name, flags in table.items():
        for trial, flag in enumerate(flags):
            cases.append(
                _case(
                    case=name,
                    trial=trial,
                    metric=HEAL_SUCCESS,
                    passed=flag,
                    score=1.0 if flag else 0.0,
                    outcome="passed" if flag else "failed",
                )
            )
    row = aggregate(cases, repeat=3, min_cases={})[0]
    assert row.pass_hat_k == pytest.approx(2 / 3)
    assert row.n_trials == 3 and row.any_fail_over_k is True


def test_errors_do_not_count_as_cases_or_false_heals() -> None:
    cases = [
        _case(case="b1/s", trial=0, passed=True, outcome="failed"),
        _case(case="b2/s", trial=0, outcome="error", passed=False, score=0.0),
    ]
    row = aggregate(cases, repeat=1, min_cases={})[0]
    assert row.n_cases == 1 and row.rate == 1.0 and row.error_rate == pytest.approx(0.5)
    assert row.any_fail_over_k is False


def test_qualifies_only_with_enough_cases_repeats_and_no_false_heal() -> None:
    cases: list[EvalCase] = []
    for i in range(30):
        for trial in range(5):
            cases.append(_case(case=f"b{i}/s", trial=trial, passed=True, score=1.0, outcome="failed"))
            cases.append(
                _case(
                    case=f"c{i}/s",
                    trial=trial,
                    metric=HEAL_SUCCESS,
                    passed=True,
                    score=1.0,
                    outcome="passed",
                )
            )
    floors = {"bug_catch": 30, "heal_success": 30}
    rows = aggregate(cases, repeat=5, min_cases=floors)
    thresholds = {"heal_success_rate": 0.66, "false_heal_rate": 0.0, "flow_recall": 0.75}
    ok, reasons = qualifies("m", "heal", rows, thresholds=thresholds, time_budget_s={"heal": 120})
    assert ok and reasons == ()
    assert format_verdict("m", "heal", ok, reasons) == "m heal: qualifies"

    thin = aggregate(cases[:2], repeat=1, min_cases=floors)
    ok, reasons = qualifies("m", "heal", thin, thresholds=thresholds, time_budget_s={"heal": 120})
    assert not ok and reasons[0].startswith("insufficient evidence")
    assert format_verdict("m", "heal", ok, reasons).split(": ", 1)[1].startswith("insufficient evidence")

    slow = [
        _case(**{**c.__dict__, "usage": {"seconds": 500.0, "input_tokens": 1.0, "output_tokens": 1.0}}) for c in cases
    ]
    slow_rows = aggregate(slow, repeat=5, min_cases=floors)
    ok, reasons = qualifies("m", "heal", slow_rows, thresholds=thresholds, time_budget_s={"heal": 120})
    assert not ok and any("p95 latency" in reason for reason in reasons)


def test_low_pass_rate_and_a_weak_fixture_are_named() -> None:
    cases: list[EvalCase] = []
    for i in range(30):
        flag = i < 15
        fixture = "strong" if flag else "weak"
        for trial in range(5):
            cases.append(
                _case(
                    fixture=fixture,
                    case=f"c{i}/s",
                    trial=trial,
                    metric=HEAL_SUCCESS,
                    passed=flag,
                    score=1.0 if flag else 0.0,
                    outcome="passed" if flag else "failed",
                )
            )
    rows = aggregate(cases, repeat=5, min_cases={"heal_success": 30})
    ok, reasons = qualifies(
        "m",
        "heal",
        [row for row in rows if row.metric == HEAL_SUCCESS],
        thresholds={"heal_success_rate": 0.66},
        time_budget_s={},
    )
    assert not ok
    assert any("pass^5" in reason for reason in reasons)
    assert any("worst fixture weak" in reason for reason in reasons)


def test_one_false_heal_disqualifies() -> None:
    cases = [_case(case=f"b{i}/s", trial=trial, passed=True, outcome="failed") for i in range(30) for trial in range(5)]
    cases.append(_case(case="b0/s", trial=4, passed=False, score=0.0, outcome="passed"))
    rows = aggregate(cases, repeat=5, min_cases={"bug_catch": 30, "heal_success": 30})
    # heal_success is missing, so the stage is not fully evidenced
    bug_only = [row for row in rows if row.metric == BUG_CATCH]
    ok, reasons = qualifies(
        "m",
        "heal",
        bug_only,
        thresholds={"heal_success_rate": 0.66, "false_heal_rate": 0.0},
        time_budget_s={"heal": 120},
    )
    # missing heal_success means the stage has only bug_catch; STAGE_METRICS still wants both,
    # and a present bug_catch row with a false heal must be named.
    assert not ok
    assert any("false heal" in reason for reason in reasons)
    assert any("missing heal_success" in reason for reason in reasons)


def test_unfinished_repeats_do_not_meet_the_case_floor() -> None:
    cases: list[EvalCase] = []
    for i in range(30):
        trials = range(5) if i == 0 else range(1)
        for trial in trials:
            cases.append(_case(case=f"b{i}/s", trial=trial, passed=True, outcome="failed"))
            cases.append(_case(case=f"c{i}/s", trial=trial, metric=HEAL_SUCCESS, passed=True, outcome="passed"))
    rows = aggregate(cases, repeat=5, min_cases={"bug_catch": 30, "heal_success": 30})
    bug = next(row for row in rows if row.metric == BUG_CATCH)
    assert bug.n_cases == 30 and bug.n_complete == 1 and bug.pass_hat_k == 1.0
    ok, reasons = qualifies("m", "heal", rows, thresholds={"heal_success_rate": 0.66}, time_budget_s={"heal": 120})
    assert not ok and any(reason.startswith("insufficient evidence") for reason in reasons)


def test_qualification_uses_pass_5_when_more_trials_were_stored() -> None:
    cases: list[EvalCase] = []
    for i in range(30):
        for trial in range(6):
            flag = trial < 5
            cases.append(
                _case(
                    case=f"c{i}/s",
                    trial=trial,
                    metric=HEAL_SUCCESS,
                    passed=flag,
                    score=1.0 if flag else 0.0,
                    outcome="passed" if flag else "failed",
                )
            )
    rows = aggregate(cases, repeat=6, min_cases={"heal_success": 30})
    assert rows[0].pass_hat_k == 0.0 and rows[0].qualify_pass_hat == 1.0
    ok, reasons = qualifies("m", "heal", rows, thresholds={"heal_success_rate": 0.66}, time_budget_s={})
    assert not ok and any("missing bug_catch" in reason for reason in reasons)
    assert not any("pass^5" in reason for reason in reasons)


def test_a_partial_extra_case_does_not_cancel_a_complete_floor() -> None:
    cases = [
        _case(
            stage="generate",
            metric=SPEC_EXECUTABILITY,
            case=f"spec-{i}",
            trial=trial,
            outcome="passed",
            passed=True,
            score=1.0,
        )
        for i in range(30)
        for trial in range(5)
    ]
    cases.append(
        _case(
            stage="generate",
            metric=SPEC_EXECUTABILITY,
            case="spec-extra",
            trial=0,
            outcome="passed",
            passed=True,
            score=1.0,
        )
    )
    rows = aggregate(cases, repeat=5, min_cases={"spec_executability": 30})
    assert rows[0].n_complete == 30
    assert rows[0].n_trials == 5
    assert rows[0].evidence == "ok"
    ok, reasons = qualifies(
        "m",
        "generate",
        rows,
        thresholds={"healthy_pass_rate": 0.6},
        time_budget_s={"generate": 600.0},
    )
    assert ok and reasons == ()


def test_a_completed_empty_generation_blocks_qualification() -> None:
    cases = [
        _case(
            stage="generate",
            metric=SPEC_EXECUTABILITY,
            fixture="full",
            case=f"spec-{i}",
            trial=trial,
            outcome="passed",
            passed=True,
            score=1.0,
        )
        for i in range(30)
        for trial in range(5)
    ]
    cases.append(
        _case(
            stage="generate",
            metric=SPEC_EXECUTABILITY,
            fixture="gap",
            case="specs",
            trial=0,
            outcome="failed",
            passed=False,
            score=0.0,
        )
    )
    cases.extend(
        _case(
            stage="generate",
            metric=SPEC_EXECUTABILITY,
            fixture="gap",
            case=f"spec-{i}",
            trial=trial,
            outcome="passed",
            passed=True,
            score=1.0,
        )
        for i in range(4)
        for trial in range(4)
    )
    rows = aggregate(cases, repeat=5, min_cases={"spec_executability": 30})
    assert rows[0].evidence == "ok" and rows[0].empty_generation
    ok, reasons = qualifies(
        "m",
        "generate",
        rows,
        thresholds={"healthy_pass_rate": 0.6},
        time_budget_s={"generate": 600.0},
    )
    assert not ok
    assert any("generated no specs" in reason for reason in reasons)


def test_a_partial_fixture_still_blocks_a_stage_without_a_floor() -> None:
    cases = [
        _case(
            stage="discover",
            metric=DISCOVERY_COVERAGE,
            fixture="full",
            case="flows",
            trial=trial,
            outcome="ok",
            passed=True,
            score=1.0,
        )
        for trial in range(5)
    ]
    cases.append(
        _case(
            stage="discover",
            metric=DISCOVERY_COVERAGE,
            fixture="partial",
            case="flows",
            trial=0,
            outcome="ok",
            passed=True,
            score=1.0,
        )
    )
    rows = aggregate(cases, repeat=5, min_cases={})
    assert rows[0].n_trials == 1
    ok, reasons = qualifies(
        "m",
        "discover",
        rows,
        thresholds={"flow_recall": 0.75},
        time_budget_s={"discover": 300.0},
    )
    assert not ok
    assert any("need 5 repeats" in reason for reason in reasons)


def test_generation_call_latency_is_compared_with_the_budget() -> None:
    cases = [
        _case(
            stage="generate",
            metric=SPEC_EXECUTABILITY,
            case=f"spec-{i}",
            trial=trial,
            outcome="passed",
            passed=True,
            score=1.0,
        )
        for i in range(30)
        for trial in range(5)
    ]
    floors = {"spec_executability": 30}
    thresholds = {"healthy_pass_rate": 0.6}
    budget = {"generate": 600.0}
    slow = aggregate(cases, repeat=5, min_cases=floors, call_latencies={("m", "generate"): [800.0]})
    ok, reasons = qualifies("m", "generate", slow, thresholds=thresholds, time_budget_s=budget)
    assert not ok and any("p95 latency" in reason for reason in reasons)
    fast = aggregate(cases, repeat=5, min_cases=floors, call_latencies={("m", "generate"): [1.0]})
    ok, reasons = qualifies("m", "generate", fast, thresholds=thresholds, time_budget_s=budget)
    assert ok and reasons == ()


@given(st.lists(st.booleans(), min_size=1, max_size=30))
def test_interval_contains_the_rate(flags: list[bool]) -> None:
    cases = [
        _case(
            case=f"b{i}/s",
            passed=flag,
            score=1.0 if flag else 0.0,
            outcome="failed" if flag else "passed",
        )
        for i, flag in enumerate(flags)
    ]
    row = aggregate(cases, repeat=1, min_cases={})[0]
    assert row.ci_low <= row.rate + 1e-9
    assert row.rate <= row.ci_high + 1e-9


def _discovery(fixtures: list[str], *, repeat: int = 5, passed: bool = True) -> list[EvalCase]:
    return [
        _case(
            fixture=fixture,
            stage="discover",
            case="flows",
            trial=trial,
            metric=DISCOVERY_COVERAGE,
            outcome="ok",
            passed=passed,
            score=1.0 if passed else 0.0,
        )
        for fixture in fixtures
        for trial in range(repeat)
    ]


def test_discovery_with_no_minimum_is_unchecked_not_ok() -> None:
    # Decision 16 Dec: discovery has no case floor. Two fixtures can still give a verdict,
    # but the evidence is "unchecked" and the line says so.
    rows = aggregate(_discovery(["shop", "todo"]), repeat=5, min_cases={"bug_catch": 30})
    assert rows[0].evidence == "unchecked" and rows[0].n_cases == 2
    ok, reasons = qualifies("m", "discover", rows, thresholds={"flow_recall": 0.75}, time_budget_s={"discover": 300})
    assert ok and reasons == ()
    notes = evidence_notes("m", "discover", rows)
    assert notes == ("discovery_coverage evidence unchecked, n=2",)
    line = format_verdict("m", "discover", ok, reasons, notes)
    assert line == "m discover: qualifies (discovery_coverage evidence unchecked, n=2)"


def test_unchecked_discovery_that_fails_says_both() -> None:
    rows = aggregate(_discovery(["shop", "todo"], passed=False), repeat=5)
    ok, reasons = qualifies("m", "discover", rows, thresholds={"flow_recall": 0.75}, time_budget_s={})
    line = format_verdict("m", "discover", ok, reasons, evidence_notes("m", "discover", rows))
    assert not ok
    assert line.startswith("m discover: does not qualify (discovery_coverage evidence unchecked, n=2): ")


def test_a_discovery_floor_still_applies_when_configured() -> None:
    rows = aggregate(_discovery(["shop", "todo"]), repeat=5, min_cases={DISCOVERY_COVERAGE: 30})
    assert rows[0].evidence == "insufficient"
    ok, reasons = qualifies("m", "discover", rows, thresholds={"flow_recall": 0.75}, time_budget_s={})
    assert not ok and reasons == ("insufficient evidence (n=2 < 30)",)
    assert evidence_notes("m", "discover", rows) == ()


def test_metrics_with_a_floor_carry_no_unchecked_note() -> None:
    heal = [_case(case=f"b{i}/s", trial=t) for i in range(30) for t in range(5)]
    rows = aggregate(heal, repeat=5, min_cases={BUG_CATCH: 30})
    assert rows[0].evidence == "ok"
    assert evidence_notes("m", "heal", rows) == ()
