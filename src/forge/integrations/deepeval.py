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

from pathlib import Path
from typing import Any

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

from forge.cases import (
    BUG_CATCH,
    DISCOVERY_COVERAGE,
    HEAL_SUCCESS,
    SPEC_EXECUTABILITY,
    EvalCase,
    load_run_cases,
    summarize,
)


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
    return [to_test_case(c) for c in load_run_cases(run_dir, target_dir)]


def error_rate_for(run_dir: str | Path, target_dir: str | Path) -> float:
    """Crash/timeout share for a stored run. Kept apart from false-heal and other outcome rates."""
    return float(summarize(load_run_cases(run_dir, target_dir)).get("error_rate", 0.0))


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
