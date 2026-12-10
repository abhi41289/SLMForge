"""Design-v2 aggregates (proposed D1/D2/D4): rates with CIs, tail measures and evidence labels.

The live qualify path (``forge recommend`` and the integrations) uses ``forge.aggregate``.
This module applies the proposed eval-harness v2 rules and feeds no score yet.

Pure functions over ``EvalCase``s and stored rows. No I/O, no model calls. Definitions are in
docs/design/eval-harness.md §9; the rules this module applies are:

1. Errors are not answers: an ``error`` trial is left out of a rate's numerator and denominator
   and counted in ``error_rate`` instead (proposed decision D1).
2. No data is not zero: an empty denominator gives ``rate = None`` and evidence ``none``.
3. The headline rate pools every scored trial over every fixture (micro, D2); per-fixture rates
   feed the worst-fixture tail.
4. Distinct cases set the sample size: Wilson intervals and minimum evidence use the number of
   distinct (fixture, case) pairs, not trials (D4). Trials feed pass^k.

Nothing here changes the numbers ``forge report`` or the integrations show today.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from forge.cases import BUG_CATCH, DISCOVERY_COVERAGE, HEAL_SUCCESS, METRICS, SPEC_EXECUTABILITY, EvalCase
from forge.scoring import latest_rows
from forge.stats import pass_hat_k, percentile, wilson_interval_p

Evidence = Literal["ok", "insufficient", "none", "unchecked"]

DEFAULT_MIN_CASES: dict[str, int] = {BUG_CATCH: 30, HEAL_SUCCESS: 30, SPEC_EXECUTABILITY: 30}
STAGE_OF_METRIC: dict[str, str] = {
    DISCOVERY_COVERAGE: "discover",
    SPEC_EXECUTABILITY: "generate",
    HEAL_SUCCESS: "heal",
    BUG_CATCH: "heal",
}


@dataclass(frozen=True)
class MetricAggregate:
    """One model × stage × metric, over all fixtures and trials of a run."""

    model: str
    stage: str
    metric: str
    n_cases: int  # distinct (fixture, case) with at least one scored trial
    n_trials: int  # scored trials (errors excluded)
    n_errors: int  # error trials
    successes: int  # scored trials that passed
    rate: float | None  # successes / n_trials
    ci_low: float | None  # Wilson 95% at `rate` with n = n_cases
    ci_high: float | None
    k: int  # most trials any case has
    pass_hat_k: float | None  # share of cases whose first k trials all passed (errors count as not passed)
    any_fail_cases: tuple[str, ...]  # "fixture/case" with at least one scored failing trial
    worst_fixture: str | None
    worst_fixture_rate: float | None
    error_rate: float  # n_errors / (n_trials + n_errors)
    tokens_per_success: float | None
    cost_per_success: float | None
    min_cases: int | None
    evidence: Evidence

    @property
    def failure_rate(self) -> float | None:
        """1 - rate. For ``bug_catch`` this is the false-heal rate."""
        return None if self.rate is None else 1.0 - self.rate

    @property
    def failure_ci(self) -> tuple[float, float] | None:
        """Mirror of the CI: for ``bug_catch`` this is the false-heal rate's interval."""
        if self.ci_low is None or self.ci_high is None:
            return None
        return (1.0 - self.ci_high, 1.0 - self.ci_low)

    @property
    def evidence_label(self) -> str:
        """Human label, e.g. ``insufficient evidence (n=12 < 30)``."""
        if self.evidence == "none":
            return "no data"
        if self.evidence == "insufficient":
            return f"insufficient evidence (n={self.n_cases} < {self.min_cases})"
        if self.evidence == "unchecked":
            return f"n={self.n_cases}, no minimum set"
        return f"n={self.n_cases}"


@dataclass(frozen=True)
class CallAggregate:
    """One model × stage, over every stored row (one row is about one bridge call)."""

    model: str
    stage: str
    n_rows: int
    n_errors: int
    error_rate: float
    p50_latency_s: float | None  # rows that made a successful call (not error, not invalid)
    p95_latency_s: float | None
    tokens_total: int
    p95_tokens: float | None
    cost_usd_total: float


def _case_key(c: EvalCase) -> tuple[str, str]:
    """Case identity. A tuple, because fixture names and case ids may both contain "/".

    Generated specs are named by list position, so ``spec-000`` in two trials is two different
    specs: their identity includes the trial (each is its own case with one trial).
    """
    if c.metric == SPEC_EXECUTABILITY:
        return (c.fixture, f"{c.case}@t{c.trial}")
    return (c.fixture, c.case)


def _label(key: tuple[str, str]) -> str:
    return f"{key[0]}/{key[1]}"


def _tokens(usage: Mapping[str, Any]) -> float:
    return float(usage.get("input_tokens", 0)) + float(usage.get("output_tokens", 0))


def evidence_for(n_cases: int, minimum: int | None) -> Evidence:
    """``none`` with no cases, ``unchecked`` with no minimum, else ``ok`` or ``insufficient``."""
    if n_cases == 0:
        return "none"
    if minimum is None:
        return "unchecked"
    return "ok" if n_cases >= minimum else "insufficient"


def aggregate_metric(
    cases: Iterable[EvalCase],
    model: str,
    metric: str,
    min_cases: Mapping[str, int] | None = None,
    extra_usage: Mapping[str, float] | None = None,
) -> MetricAggregate:
    """Aggregate one model's cases for one metric. See module docstring for the rules.

    ``extra_usage`` is usage spent for this metric outside its cases (the generate call, whose
    usage sits on the ``generate/specs`` header row); it counts toward tokens and cost per success.
    """
    mins = DEFAULT_MIN_CASES if min_cases is None else min_cases
    mine = [c for c in cases if c.model == model and c.metric == metric]
    scored = [c for c in mine if c.outcome != "error"]
    errors = [c for c in mine if c.outcome == "error"]
    successes = sum(1 for c in scored if c.passed)
    distinct = {_case_key(c) for c in scored}
    n_cases, n_trials = len(distinct), len(scored)

    rate = successes / n_trials if n_trials else None
    ci_low = ci_high = None
    if rate is not None:
        ci_low, ci_high = wilson_interval_p(rate, n_cases)

    by_case: dict[tuple[str, str], int] = defaultdict(int)
    for c in mine:
        by_case[_case_key(c)] += 1
    k = max(by_case.values(), default=0)
    ordered = sorted(mine, key=lambda c: (_case_key(c), c.trial))
    trials = [(_case_key(c), c.passed and c.outcome != "error") for c in ordered]
    # Generated specs are named by list position (spec-000), so the same id in two trials is not
    # the same spec. pass^k is undefined for them until P3b-1 defines a cross-trial unit.
    phk = pass_hat_k(trials, k) if k and metric != SPEC_EXECUTABILITY else None

    any_fail = tuple(_label(key) for key in sorted({_case_key(c) for c in scored if not c.passed}))

    per_fixture: dict[str, list[bool]] = defaultdict(list)
    for c in scored:
        per_fixture[c.fixture].append(c.passed)
    fixture_rates = {fx: sum(v) / len(v) for fx, v in per_fixture.items()}
    worst_fx = min(sorted(fixture_rates), key=lambda fx: fixture_rates[fx]) if fixture_rates else None

    extra = extra_usage or {}
    tokens = sum(_tokens(c.usage) for c in mine) + _tokens(extra)
    cost = sum(float(c.usage.get("cost_usd", 0.0)) for c in mine) + float(extra.get("cost_usd", 0.0))
    minimum = mins.get(metric)
    total = n_trials + len(errors)
    return MetricAggregate(
        model=model,
        stage=STAGE_OF_METRIC.get(metric, ""),
        metric=metric,
        n_cases=n_cases,
        n_trials=n_trials,
        n_errors=len(errors),
        successes=successes,
        rate=rate,
        ci_low=ci_low,
        ci_high=ci_high,
        k=k,
        pass_hat_k=phk,
        any_fail_cases=any_fail,
        worst_fixture=worst_fx,
        worst_fixture_rate=fixture_rates[worst_fx] if worst_fx is not None else None,
        error_rate=len(errors) / total if total else 0.0,
        tokens_per_success=tokens / successes if successes else None,
        cost_per_success=cost / successes if successes else None,
        min_cases=minimum,
        evidence=evidence_for(n_cases, minimum),
    )


def generate_call_usage(rows: Iterable[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Usage of the generate calls per model, from the ``generate/specs`` header rows."""
    out: dict[str, dict[str, float]] = defaultdict(lambda: {"input_tokens": 0.0, "output_tokens": 0.0, "cost_usd": 0.0})
    for row in latest_rows(list(rows)):
        if row["stage"] == "generate" and row["case"] == "specs":
            totals = out[row["model"]]
            for k in totals:
                totals[k] += float(row.get("usage", {}).get(k, 0.0))
    return dict(out)


def aggregate_cases(
    cases: Iterable[EvalCase],
    min_cases: Mapping[str, int] | None = None,
    rows: Iterable[dict[str, Any]] | None = None,
) -> dict[tuple[str, str], MetricAggregate]:
    """Every (model, metric) present in the cases, keyed by (model, metric).

    Pass the run's ``rows`` so the generate call's usage counts toward ``spec_executability``'s
    tokens and cost per success.
    """
    cases = list(cases)
    gen_usage = generate_call_usage(rows) if rows is not None else {}
    keys = {(c.model, c.metric) for c in cases}
    # A generate call that wrote 0 specs has a header row but no cases: keep it as "no data".
    keys |= {(m, SPEC_EXECUTABILITY) for m in gen_usage}
    present = sorted(keys, key=lambda p: (p[0], METRICS.index(p[1])))
    return {
        (m, metric): aggregate_metric(
            cases, m, metric, min_cases, gen_usage.get(m) if metric == SPEC_EXECUTABILITY else None
        )
        for m, metric in present
    }


def aggregate_calls(rows: Iterable[dict[str, Any]]) -> dict[tuple[str, str], CallAggregate]:
    """Errors, latency, tokens and cost per model × stage, from raw rows.

    Reads rows rather than cases so the generate call (the ``generate/specs`` header row, which
    has no ``EvalCase``) is counted. Retried rows are de-duplicated with ``latest_rows``.
    """
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in latest_rows(list(rows)):
        groups[(row["model"], row["stage"])].append(row)
    out: dict[tuple[str, str], CallAggregate] = {}
    for (model, stage), group in sorted(groups.items()):
        errors = sum(1 for r in group if r["outcome"] == "error")
        # Invalid specs are rejected by Forge without a bridge call: not call samples.
        ok = [r for r in group if r["outcome"] not in ("error", "invalid")]
        seconds = [float(r.get("usage", {}).get("seconds", 0.0)) for r in ok]
        tokens = [_tokens(r.get("usage", {})) for r in ok]
        out[(model, stage)] = CallAggregate(
            model=model,
            stage=stage,
            n_rows=len(group),
            n_errors=errors,
            error_rate=errors / len(group),
            p50_latency_s=percentile(seconds, 50) if seconds else None,
            p95_latency_s=percentile(seconds, 95) if seconds else None,
            tokens_total=int(sum(_tokens(r.get("usage", {})) for r in group)),
            p95_tokens=percentile(tokens, 95) if tokens else None,
            cost_usd_total=sum(float(r.get("usage", {}).get("cost_usd", 0.0)) for r in group),
        )
    return out
