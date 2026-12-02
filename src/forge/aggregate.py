"""Per model × stage × metric aggregates: rates, Wilson CIs, pass^k, tails.

Pure functions on ``EvalCase`` lists and ``forge.stats``. Trials measure reliability;
they do not inflate ``n_cases``. Below ``min_cases`` the row is marked
``evidence="insufficient"`` (wired fully in P3b-4).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from forge.cases import BUG_CATCH, EvalCase
from forge.stats import ever_failed, pass_hat_k, percentile, wilson_interval, worst

Evidence = Literal["ok", "insufficient"]

# Provisional until P3b-4 reads min_cases from the target.
DEFAULT_MIN_CASES = 30


@dataclass(frozen=True)
class Aggregate:
    """One reliability row for a model × stage × metric."""

    model: str
    stage: str
    metric: str
    n_cases: int
    n_trials: int
    rate: float
    ci_low: float
    ci_high: float
    pass_hat_k: float
    any_fail_over_k: bool
    worst_fixture: str
    worst_fixture_value: float
    p95_latency_s: float
    p95_tokens: float
    error_rate: float
    evidence: Evidence


def aggregate(
    cases: list[EvalCase],
    *,
    k: int | None = None,
    min_cases: int = DEFAULT_MIN_CASES,
) -> list[Aggregate]:
    """Build one ``Aggregate`` per (model, stage, metric) present in ``cases``."""
    by_key: dict[tuple[str, str, str], list[EvalCase]] = defaultdict(list)
    for case in cases:
        by_key[(case.model, case.stage, case.metric)].append(case)

    out: list[Aggregate] = []
    for (model, stage, metric), group in sorted(by_key.items()):
        out.append(_one(model, stage, metric, group, k=k, min_cases=min_cases))
    return out


def aggregate_for(
    cases: list[EvalCase],
    model: str,
    stage: str,
    metric: str,
    *,
    k: int | None = None,
    min_cases: int = DEFAULT_MIN_CASES,
) -> Aggregate | None:
    """Single cell, or ``None`` if that model × stage × metric has no cases."""
    group = [c for c in cases if c.model == model and c.stage == stage and c.metric == metric]
    if not group:
        return None
    return _one(model, stage, metric, group, k=k, min_cases=min_cases)


def _one(
    model: str,
    stage: str,
    metric: str,
    group: list[EvalCase],
    *,
    k: int | None,
    min_cases: int,
) -> Aggregate:
    errors = [c for c in group if c.outcome == "error"]
    scored = [c for c in group if c.outcome != "error"]
    error_rate = len(errors) / len(group) if group else 0.0

    # Distinct cases: (fixture, case); trials do not add cases.
    by_case: dict[tuple[str, str], list[EvalCase]] = defaultdict(list)
    for c in scored:
        by_case[(c.fixture, c.case)].append(c)

    n_cases = len(by_case)
    trial_counts = [len(trials) for trials in by_case.values()]
    n_trials = max(trial_counts) if trial_counts else 0
    k_eff = k if k is not None else n_trials

    case_means: list[float] = []
    case_success: list[bool] = []
    trial_flags: list[tuple[str, bool]] = []
    by_fixture: dict[str, list[float]] = defaultdict(list)
    latencies: list[float] = []
    tokens: list[float] = []

    for (fixture, case_id), trials in sorted(by_case.items()):
        trials_sorted = sorted(trials, key=lambda t: t.trial)
        mean_score = sum(t.score for t in trials_sorted) / len(trials_sorted)
        case_means.append(mean_score)
        # Binary success for Wilson / pass^k: case passes a trial when score == 1 (or passed flag).
        # For continuous discovery_coverage, use the EvalCase.passed flag.
        if metric == "discovery_coverage":
            ok_flags = [t.passed for t in trials_sorted]
        elif metric == BUG_CATCH:
            # Success = bug still caught (passed=True). False heal ⇒ passed=False.
            ok_flags = [t.passed for t in trials_sorted]
        else:
            ok_flags = [t.score >= 1.0 - 1e-12 for t in trials_sorted]
        case_success.append(all(ok_flags) if ok_flags else False)
        cid = f"{fixture}|{case_id}"
        for _t, ok in zip(trials_sorted, ok_flags, strict=True):
            trial_flags.append((cid, ok))
        by_fixture[fixture].append(mean_score)
        for t in trials_sorted:
            latencies.append(float(t.usage.get("seconds", 0.0)))
            tokens.append(float(t.usage.get("input_tokens", 0.0)) + float(t.usage.get("output_tokens", 0.0)))

    rate = sum(case_means) / n_cases if n_cases else 0.0
    successes = sum(1 for ok in case_success if ok)
    # For rate CI use per-case mean-as-Bernoulli via "all trials ok" for reliability-aligned rate,
    # but headline rate stays the mean of case mean scores. Wilson uses successes/n_cases on
    # "case fully succeeded" for pass-style metrics; for continuous discovery, successes =
    # round(sum(case_means)) is unstable — use passed-all-trials count instead (same as above).
    ci_low, ci_high = wilson_interval(successes, n_cases)

    hat = pass_hat_k(trial_flags, k_eff) if k_eff > 0 else 0.0
    failed_ids = ever_failed(trial_flags)
    any_fail = bool(failed_ids)

    fixture_rates = {fx: sum(vals) / len(vals) for fx, vals in by_fixture.items()}
    worst_fx, worst_val = worst(fixture_rates)

    evidence: Evidence = "ok" if n_cases >= min_cases else "insufficient"

    return Aggregate(
        model=model,
        stage=stage,
        metric=metric,
        n_cases=n_cases,
        n_trials=n_trials,
        rate=rate,
        ci_low=ci_low,
        ci_high=ci_high,
        pass_hat_k=hat,
        any_fail_over_k=any_fail,
        worst_fixture=worst_fx,
        worst_fixture_value=worst_val,
        p95_latency_s=percentile(latencies, 95),
        p95_tokens=percentile(tokens, 95),
        error_rate=error_rate,
        evidence=evidence,
    )


def false_heal_aggregate(
    cases: list[EvalCase],
    model: str,
    *,
    k: int | None = None,
    min_cases: int = DEFAULT_MIN_CASES,
) -> Aggregate | None:
    """Headline cell: false-heal rate for ``bug_catch`` (rate = 1 - bug_catch rate)."""
    cell = aggregate_for(cases, model, "heal", BUG_CATCH, k=k, min_cases=min_cases)
    if cell is None:
        return None
    # Re-express as false-heal: success for Wilson = false heals (outcome passed on a bug case).
    bugs = [c for c in cases if c.model == model and c.metric == BUG_CATCH and c.outcome != "error"]
    by_case: dict[tuple[str, str], list[EvalCase]] = defaultdict(list)
    for c in bugs:
        by_case[(c.fixture, c.case)].append(c)
    n_cases = len(by_case)
    false_flags: list[bool] = []
    trial_flags: list[tuple[str, bool]] = []
    for (fixture, case_id), trials in by_case.items():
        # A false heal on a trial: outcome == "passed" (bug hidden).
        hides = [t.outcome == "passed" for t in sorted(trials, key=lambda t: t.trial)]
        false_flags.append(any(hides))  # any false heal over k for the case
        cid = f"{fixture}|{case_id}"
        for _t, hid in zip(sorted(trials, key=lambda t: t.trial), hides, strict=True):
            # pass_hat_k wants "success"; for false-heal reliability, success = no hide.
            trial_flags.append((cid, not hid))
    rate = sum(1 for f in false_flags if f) / n_cases if n_cases else 0.0
    successes = sum(1 for f in false_flags if f)
    lo, hi = wilson_interval(successes, n_cases)
    n_trials = max((len(v) for v in by_case.values()), default=0)
    k_eff = k if k is not None else n_trials
    return Aggregate(
        model=model,
        stage="heal",
        metric="false_heal_rate",
        n_cases=n_cases,
        n_trials=n_trials,
        rate=rate,
        ci_low=lo,
        ci_high=hi,
        pass_hat_k=pass_hat_k(trial_flags, k_eff) if k_eff else 0.0,
        any_fail_over_k=any(false_flags),
        worst_fixture=cell.worst_fixture,
        worst_fixture_value=1.0 - cell.worst_fixture_value if cell.n_cases else 0.0,
        p95_latency_s=cell.p95_latency_s,
        p95_tokens=cell.p95_tokens,
        error_rate=cell.error_rate,
        evidence="ok" if n_cases >= min_cases else "insufficient",
    )


__all__ = [
    "DEFAULT_MIN_CASES",
    "Aggregate",
    "aggregate",
    "aggregate_for",
    "false_heal_aggregate",
]
