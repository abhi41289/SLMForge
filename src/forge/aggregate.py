"""Per model × stage × metric aggregates: Wilson intervals, pass^k and a qualify verdict.

Rates use distinct cases. Repeats and seeds do not add cases: a case is one
(fixture, case) pair, and a heal case is one (fixture, variant, spec).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from forge.cases import BUG_CATCH, DISCOVERY_COVERAGE, HEAL_SUCCESS, SPEC_EXECUTABILITY, EvalCase
from forge.stats import ever_failed, pass_hat_k, percentile, wilson_interval, worst

# pass^5 is the bar in the rigor note. Fewer repeats cannot qualify a model.
QUALIFY_REPEATS = 5
WORST_FIXTURE_GAP = 0.15

STAGE_METRICS: dict[str, tuple[str, ...]] = {
    "discover": (DISCOVERY_COVERAGE,),
    "generate": (SPEC_EXECUTABILITY,),
    "heal": (HEAL_SUCCESS, BUG_CATCH),
}

# Higher-is-better pass^k bars. bug_catch is special: the bar is zero false heals.
_THRESHOLD_KEY = {
    DISCOVERY_COVERAGE: "flow_recall",
    SPEC_EXECUTABILITY: "healthy_pass_rate",
    HEAL_SUCCESS: "heal_success_rate",
}


@dataclass(frozen=True)
class MetricAggregate:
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
    mean_fixture: float
    p95_latency_s: float
    p95_tokens: float
    error_rate: float
    evidence: str  # "ok" | "insufficient" | "unchecked" (no minimum set for this metric)
    min_cases: int = 0
    n_complete: int = 0  # scored cases that have ``repeat`` trials
    qualify_pass_hat: float = 0.0  # pass^5, the qualification bar
    empty_generation: bool = False  # a finished trial returned no specs


def aggregate(
    cases: Sequence[EvalCase],
    *,
    repeat: int,
    min_cases: dict[str, int] | None = None,
    call_latencies: dict[tuple[str, str], list[float]] | None = None,
) -> list[MetricAggregate]:
    """One row per model × stage × metric present in ``cases``.

    ``call_latencies`` is extra bridge-call seconds keyed by (model, stage). Generation
    headers are not cases, but their latency still counts toward the stage p95.
    """
    floors = min_cases or {}
    calls = call_latencies or {}
    grouped: dict[tuple[str, str, str], list[EvalCase]] = defaultdict(list)
    for case in cases:
        grouped[(case.model, case.stage, case.metric)].append(case)
    rows = [
        _one(key, group, repeat=repeat, floors=floors, call_seconds=calls.get((key[0], key[1]), []))
        for key, group in grouped.items()
    ]
    return sorted(rows, key=lambda row: (row.model, row.stage, row.metric))


def enough_evidence(row: MetricAggregate) -> bool:
    """True unless the metric has a minimum and too few complete cases. ``unchecked`` counts as enough."""
    return row.evidence != "insufficient"


def evidence_notes(model: str, stage: str, rows: Sequence[MetricAggregate]) -> tuple[str, ...]:
    """Notes for metrics with no case minimum, e.g. ``discovery_coverage evidence unchecked, n=2``.

    They do not block a verdict, but a verdict from two cases must say so (decision 16 Dec).
    """
    wanted = STAGE_METRICS.get(stage, ())
    return tuple(
        f"{row.metric} evidence unchecked, n={row.n_cases}"
        for row in rows
        if row.model == model and row.stage == stage and row.metric in wanted and row.evidence == "unchecked"
    )


def evidence_count(row: MetricAggregate) -> int:
    """Cases that count toward the floor: a full set of repeats, not a partial one."""
    if row.min_cases and row.n_complete < row.min_cases:
        return row.n_complete
    return row.n_cases


def qualifies(
    model: str,
    stage: str,
    rows: Sequence[MetricAggregate],
    *,
    thresholds: dict[str, float],
    time_budget_s: dict[str, float] | None = None,
    qualify_k: int = QUALIFY_REPEATS,
) -> tuple[bool, tuple[str, ...]]:
    """Whether ``model`` qualifies for ``stage``.

    Returns ``(qualifies, reasons)``. Reasons are ``insufficient evidence (...)`` lines,
    or the bars that were missed. True with an empty reason list means the model qualifies.
    """
    # qualify_pass_hat is always pass^5. The label and the gate use that same k.
    if qualify_k != QUALIFY_REPEATS:
        qualify_k = QUALIFY_REPEATS
    wanted = STAGE_METRICS.get(stage, ())
    if not wanted:
        return False, ("insufficient evidence (n=0)",)
    by_metric = {row.metric: row for row in rows if row.model == model and row.stage == stage and row.metric in wanted}
    if not by_metric:
        return False, ("insufficient evidence (n=0)",)
    reasons: list[str] = []
    thin = False
    for metric in wanted:
        row = by_metric.get(metric)
        if row is None:
            thin = True
            reasons.append(f"insufficient evidence (missing {metric})")
        elif not enough_evidence(row):
            thin = True
            reasons.append(f"insufficient evidence (n={evidence_count(row)} < {row.min_cases})")
    if thin:
        for row in by_metric.values():
            if enough_evidence(row):
                reasons.extend(_metric_reasons(row, thresholds, qualify_k))
        return False, tuple(reasons)
    for metric in wanted:
        reasons.extend(_metric_reasons(by_metric[metric], thresholds, qualify_k))
    budgets = time_budget_s or {}
    if stage in budgets:
        p95 = max(row.p95_latency_s for row in by_metric.values())
        budget = float(budgets[stage])
        if p95 > budget:
            reasons.append(f"p95 latency {p95:.1f}s exceeds {budget:.0f}s")
    return (not reasons), tuple(reasons)


def format_verdict(model: str, stage: str, ok: bool, reasons: Sequence[str], notes: Sequence[str] = ()) -> str:
    """One line: qualifies, does not qualify, or insufficient evidence.

    ``notes`` (from ``evidence_notes``) are added in brackets to a qualifies or does-not-qualify line.
    """
    if any(reason.startswith("insufficient evidence") for reason in reasons):
        return f"{model} {stage}: " + "; ".join(reasons)
    tail = f" ({'; '.join(notes)})" if notes else ""
    if ok:
        return f"{model} {stage}: qualifies{tail}"
    return f"{model} {stage}: does not qualify{tail}: " + "; ".join(reasons)


def _metric_reasons(row: MetricAggregate, thresholds: dict[str, float], qualify_k: int) -> list[str]:
    reasons: list[str] = []
    if row.n_trials < qualify_k:
        reasons.append(f"{row.metric}: need {qualify_k} repeats (have {row.n_trials})")
    elif row.metric == BUG_CATCH:
        if row.any_fail_over_k or row.qualify_pass_hat < 1.0:
            reasons.append(f"{row.metric}: false heal in at least one repeat")
    else:
        bar = float(thresholds.get(_THRESHOLD_KEY[row.metric], 1.0))
        if row.qualify_pass_hat < bar:
            reasons.append(f"{row.metric}: pass^{qualify_k} {row.qualify_pass_hat:.0%} < {bar:.0%}")
    if row.metric == SPEC_EXECUTABILITY and row.empty_generation:
        reasons.append(f"{row.metric}: a fixture generated no specs")
    gap = row.mean_fixture - row.worst_fixture_value
    if row.n_cases and gap > WORST_FIXTURE_GAP:
        reasons.append(f"{row.metric}: worst fixture {row.worst_fixture} is {gap:.2f} below the mean")
    return reasons


def _one(
    key: tuple[str, str, str],
    group: list[EvalCase],
    *,
    repeat: int,
    floors: dict[str, int],
    call_seconds: list[float],
) -> MetricAggregate:
    model, stage, metric = key
    by_case: dict[tuple[str, str], list[EvalCase]] = defaultdict(list)
    for case in group:
        by_case[(case.fixture, case.case)].append(case)

    scored_cases: list[tuple[tuple[str, str], list[EvalCase]]] = []
    for case_key, trials in by_case.items():
        scored = sorted((trial for trial in trials if trial.outcome != "error"), key=lambda trial: trial.trial)
        if scored:
            scored_cases.append((case_key, scored))

    successes = sum(1 for _, trials in scored_cases if all(trial.passed for trial in trials))
    n_cases = len(scored_cases)
    rate = successes / n_cases if n_cases else 0.0
    ci_low, ci_high = wilson_interval(successes, n_cases)

    pairs: list[tuple[str, bool]] = []
    for (fixture, case_id), trials in scored_cases:
        ident = f"{fixture}|{case_id}"
        pairs.extend((ident, trial.passed) for trial in trials)
    k = repeat if repeat > 0 else 1
    n_complete = sum(1 for _, trials in scored_cases if len(trials) >= k)
    floor = int(floors.get(metric, 0))
    complete_lengths = [len(trials) for _, trials in scored_cases if len(trials) >= k]
    # Once enough cases finish every trial, a leftover partial case does not reset the repeat count.
    if floor and len(complete_lengths) >= floor:
        observed = min(complete_lengths)
    else:
        observed = min((len(trials) for _, trials in scored_cases), default=0)
    phk = pass_hat_k(pairs, k)
    qualify_pairs = list(pairs)
    empty_fixtures: set[str] = set()
    for (fixture, case_id), trials in scored_cases:
        if case_id == "specs" and any(not trial.passed for trial in trials):
            empty_fixtures.add(fixture)
            # A finished empty batch is a failure even when it did not happen on all 5 trials.
            short = QUALIFY_REPEATS - len(trials)
            if short > 0:
                qualify_pairs.extend((f"{fixture}|{case_id}", False) for _ in range(short))
    qualify_pass = pass_hat_k(qualify_pairs, QUALIFY_REPEATS)
    failed = ever_failed(pairs)

    by_fixture: dict[str, list[bool]] = defaultdict(list)
    for (fixture, _), trials in scored_cases:
        if fixture in empty_fixtures:
            continue
        by_fixture[fixture].append(all(trial.passed for trial in trials))
    for fixture in empty_fixtures:
        by_fixture[fixture] = [False]
    fixture_rates = {name: sum(flags) / len(flags) for name, flags in by_fixture.items()}
    worst_name, worst_value = worst(fixture_rates)
    mean_fixture = sum(fixture_rates.values()) / len(fixture_rates) if fixture_rates else 0.0

    flat = [trial for _, trials in scored_cases for trial in trials]
    latencies = [float(trial.usage.get("seconds", 0.0)) for trial in flat]
    tokens = [
        float(trial.usage.get("input_tokens", 0.0)) + float(trial.usage.get("output_tokens", 0.0)) for trial in flat
    ]
    all_rows = [trial for trials in by_case.values() for trial in trials]
    error_rate = sum(1 for trial in all_rows if trial.outcome == "error") / len(all_rows) if all_rows else 0.0
    # No minimum for this metric (discovery, decision 16 Dec) is "unchecked", never "ok".
    evidence = "unchecked" if not floor else ("insufficient" if n_complete < floor else "ok")
    case_p95 = percentile(latencies, 95)
    call_p95 = percentile(call_seconds, 95)
    return MetricAggregate(
        model=model,
        stage=stage,
        metric=metric,
        n_cases=n_cases,
        n_trials=observed,
        n_complete=n_complete,
        rate=rate,
        ci_low=ci_low,
        ci_high=ci_high,
        pass_hat_k=phk,
        qualify_pass_hat=qualify_pass,
        any_fail_over_k=bool(failed),
        worst_fixture=worst_name,
        worst_fixture_value=worst_value,
        mean_fixture=mean_fixture,
        p95_latency_s=max(case_p95, call_p95),
        p95_tokens=percentile(tokens, 95),
        error_rate=error_rate,
        evidence=evidence,
        min_cases=floor,
        empty_generation=bool(empty_fixtures),
    )
