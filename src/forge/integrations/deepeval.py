"""DeepEval integration: SLM Forge outcome metrics as DeepEval metrics.

Usage (in a pytest file run with ``deepeval test run`` or plain ``pytest``)::

    from forge.integrations.deepeval import load_test_cases, metrics_for
    cases = load_test_cases("results/<run_id>", "targets/<agent>")

    @pytest.mark.parametrize("tc", cases, ids=lambda tc: tc.name)
    def test_case(tc):
        assert_test(tc, metrics_for(tc))

The metrics never call an LLM: the score was decided by a product outcome (a test ran,
a planted bug was caught) when the run was collected. They only read it back.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

from forge.aggregate import aggregate, enough_evidence, evidence_count, evidence_notes, format_verdict, qualifies
from forge.cases import (
    BUG_CATCH,
    DISCOVERY_COVERAGE,
    HEAL_SUCCESS,
    SPEC_EXECUTABILITY,
    EvalCase,
    generation_call_seconds,
    load_run_cases,
)
from forge.store import RunStore


def to_test_case(case: EvalCase) -> LLMTestCase:
    usage = case.usage
    return LLMTestCase(
        name=case.id,
        input=case.input,
        actual_output=case.output,
        expected_output=case.expected,
        metadata={
            "forge": {
                "metric": case.metric,
                "score": case.score,
                "passed": case.passed,
                "reason": case.reason,
                "model": case.model,
                "fixture": case.fixture,
                "stage": case.stage,
                "case": case.case,
                "outcome": case.outcome,
            }
        },
        tags=[case.model, case.fixture, case.stage],
        input_token_count=int(usage.get("input_tokens", 0)) or None,
        output_token_count=int(usage.get("output_tokens", 0)) or None,
        completion_time=usage.get("seconds") or None,
        token_cost=usage.get("cost_usd") or None,
    )


def load_test_cases(run_dir: str | Path, target_dir: str | Path) -> list[LLMTestCase]:
    """Load a collected run as DeepEval test cases, scored with the target's thresholds."""
    from forge.targets import load_target

    run_dir, target_dir = Path(run_dir), Path(target_dir)
    target = load_target(target_dir / "target.yaml")
    cases = load_run_cases(run_dir, target_dir)
    repeat = 1
    manifest_path = run_dir / "manifest.json"
    if manifest_path.exists():
        repeat = int(json.loads(manifest_path.read_text(encoding="utf-8")).get("repeat") or 1)
    calls = generation_call_seconds(RunStore(run_dir.parent, run_dir.name).rows())
    return [
        to_test_case(case)
        for case in _with_intervals(cases, repeat=repeat, min_cases=target.min_cases, call_latencies=calls)
    ]


def reliability_report(
    cases: list[EvalCase],
    *,
    repeat: int,
    min_cases: dict[str, int],
    thresholds: dict[str, float],
    time_budget_s: dict[str, float],
    stages: list[str],
    call_latencies: dict[tuple[str, str], list[float]] | None = None,
) -> str:
    """Aggregate table a ``deepeval test run`` can print after the per-case results."""
    rows = aggregate(cases, repeat=repeat, min_cases=min_cases, call_latencies=call_latencies)
    models: list[str] = []
    for case in cases:
        if case.model not in models:
            models.append(case.model)
    lines = ["model | stage | verdict"]
    for model in models:
        for stage in stages:
            ok, reasons = qualifies(model, stage, rows, thresholds=thresholds, time_budget_s=time_budget_s)
            lines.append(format_verdict(model, stage, ok, reasons, evidence_notes(model, stage, rows)))
    return "\n".join(lines)


def _with_intervals(
    cases: list[EvalCase],
    *,
    repeat: int,
    min_cases: dict[str, int],
    call_latencies: dict[tuple[str, str], list[float]] | None = None,
) -> list[EvalCase]:
    rows = {
        (row.model, row.stage, row.metric): row
        for row in aggregate(cases, repeat=repeat, min_cases=min_cases, call_latencies=call_latencies)
    }
    out: list[EvalCase] = []
    for case in cases:
        row = rows.get((case.model, case.stage, case.metric))
        if row is None:
            out.append(case)
            continue
        if not enough_evidence(row):
            reason = (
                f"insufficient evidence (n={evidence_count(row)} < {row.min_cases}); "
                f"p95 {row.p95_latency_s:.1f}s; {case.reason}"
            )
        else:
            reason = (
                f"{case.reason}; CI [{row.ci_low:.3f}, {row.ci_high:.3f}] "
                f"pass^{row.n_trials} {row.pass_hat_k:.0%}; p95 {row.p95_latency_s:.1f}s"
            )
            if row.evidence == "unchecked":
                reason += f"; evidence unchecked (n={row.n_cases}, no minimum)"
        if row.error_rate:
            reason += f"; error_rate {row.error_rate:.0%}"
        out.append(replace(case, reason=reason))
    return out


class _OutcomeMetric(BaseMetric):
    """Reads the outcome score stored on the test case. Applies only to its own stage's cases."""

    metric_name = ""

    def __init__(self, threshold: float = 1.0) -> None:
        self.threshold = threshold
        self.async_mode = False
        self.include_reason = True
        self.strict_mode = False
        self.verbose_mode = False

    def measure(self, test_case: LLMTestCase, *args: Any, **kwargs: Any) -> float:
        info = (test_case.metadata or {}).get("forge", {})
        if info.get("metric") != self.metric_name:
            self.score, self.success = 1.0, True
            self.reason = f"not a {self.metric_name} case"
            self.skipped = True
            return 1.0
        self.score = float(info["score"])
        self.success = bool(info["passed"]) and self.score >= float(self.threshold or 0.0)
        self.reason = str(info["reason"])
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args: Any, **kwargs: Any) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return bool(self.success)

    @property
    def __name__(self) -> str:
        return self.metric_name


class DiscoveryCoverage(_OutcomeMetric):
    """Share of the answer key's flows the agent found (critical flows must all be found)."""

    metric_name = DISCOVERY_COVERAGE

    def __init__(self, threshold: float = 0.0) -> None:
        # Pass/fail already applied the target's flow_recall threshold at scoring time.
        super().__init__(threshold)


class SpecExecutability(_OutcomeMetric):
    """1 if the generated test is well-formed and passes on the healthy app."""

    metric_name = SPEC_EXECUTABILITY


class HealSuccess(_OutcomeMetric):
    """1 if a cosmetic break (renamed id, moved button) was healed into a passing test."""

    metric_name = HEAL_SUCCESS


class BugCatch(_OutcomeMetric):
    """1 if a planted real bug still fails after healing. 0 is a false heal."""

    metric_name = BUG_CATCH


_BY_NAME: dict[str, type[_OutcomeMetric]] = {
    DISCOVERY_COVERAGE: DiscoveryCoverage,
    SPEC_EXECUTABILITY: SpecExecutability,
    HEAL_SUCCESS: HealSuccess,
    BUG_CATCH: BugCatch,
}


def metrics_for(test_case: LLMTestCase) -> list[BaseMetric]:
    """The one metric that applies to this test case."""
    name = (test_case.metadata or {}).get("forge", {}).get("metric", "")
    return [_BY_NAME[name]()]


def all_metrics() -> list[BaseMetric]:
    return [cls() for cls in _BY_NAME.values()]
