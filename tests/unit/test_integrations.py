"""DeepEval and Promptfoo integrations read the same outcome scores."""

import json
from pathlib import Path

import pytest

from forge.bridge import BridgeClient
from forge.cases import BUG_CATCH, load_run_cases
from forge.integrations import promptfoo as pf
from forge.runner import RunConfig, Runner
from forge.store import RunStore
from forge.targets import Target
from tests.conftest import ARGUS, ROOT


def _collect(target: Target, tmp_path: Path) -> RunStore:
    s = RunStore(tmp_path, "r1")
    config = RunConfig(
        target=target,
        target_dir=ARGUS,
        models=["ollama/good", "ollama/sloppy"],
        fixtures=["shop-lite"],
        stages=["discover", "generate", "heal"],
        store=s,
    )
    Runner(config, BridgeClient(target.bridge, cwd=ROOT), log=lambda _: None).run()
    return s


def test_deepeval_metrics_read_outcomes(fake_target: Target, tmp_path: Path) -> None:
    de = pytest.importorskip("forge.integrations.deepeval")
    store = _collect(fake_target, tmp_path)
    cases = de.load_test_cases(store.dir, ARGUS)
    assert len(cases) == len(load_run_cases(store.dir, ARGUS))
    for tc in cases:
        (metric,) = de.metrics_for(tc)
        info = tc.metadata["forge"]
        assert metric.measure(tc) == info["score"]
        assert metric.is_successful() == info["passed"]
        assert metric.__name__ == info["metric"]
    hidden = [tc for tc in cases if tc.metadata["forge"]["metric"] == BUG_CATCH and "ollama/sloppy" in tc.tags]
    assert hidden and not any(tc.metadata["forge"]["passed"] for tc in hidden)


def test_deepeval_metric_skips_other_stages(fake_target: Target, tmp_path: Path) -> None:
    de = pytest.importorskip("forge.integrations.deepeval")
    store = _collect(fake_target, tmp_path)
    tc = next(t for t in de.load_test_cases(store.dir, ARGUS) if t.metadata["forge"]["stage"] == "discover")
    metric = de.BugCatch()
    metric.measure(tc)
    assert metric.is_successful() and metric.skipped


def test_promptfoo_provider_and_assertions(fake_target: Target, tmp_path: Path) -> None:
    def cell(model: str, stage: str) -> dict:  # type: ignore[type-arg]
        config = {"target": str(ARGUS), "model": model, "results": str(tmp_path)}
        bridge = BridgeClient(fake_target.bridge, cwd=ROOT)
        return pf._run(config, {"fixture": "shop-lite", "stage": stage}, target=fake_target, bridge=bridge)

    good_heal, sloppy_heal = cell("ollama/good", "heal"), cell("ollama/sloppy", "heal")
    assert (tmp_path / "ollama_good-r1").is_dir()
    good_hidden = pf.false_heal_rate(good_heal["output"])
    assert good_hidden["pass"] is False
    assert good_hidden["reason"].startswith("insufficient evidence (n=")
    assert "ci_low" in good_hidden["namedScores"]
    bad = pf.false_heal_rate(sloppy_heal["output"])
    assert bad["pass"] is False and bad["score"] == 0.0 and "b1-wrong-total/s-cart" in bad["reason"]
    assert bad["reason"].startswith("insufficient evidence")
    healed = pf.heal_success(good_heal["output"])
    assert healed["pass"] is False and healed["reason"].startswith("insufficient evidence (n=")
    assert pf.discovery_coverage(good_heal["output"])["reason"].startswith("no ")  # not applicable here

    gen = cell("ollama/sloppy", "generate")
    data = json.loads(gen["output"])
    assert {c["stage"] for c in data["cases"]} == {"generate"}
    assert pf.spec_executability(gen["output"])["pass"] is False
    assert gen["tokenUsage"]["total"] > 0

    disc = cell("ollama/good", "discover")
    covered = pf.discovery_coverage(disc["output"])
    assert covered["pass"] is True and covered["score"] == 1.0
    assert covered["reason"].startswith("found 4/4 flows")
    assert "CI [" in covered["reason"] and "pass^" in covered["reason"]
    assert "evidence unchecked (n=1, no minimum)" in covered["reason"]
    assert covered["namedScores"]["rate"] == pytest.approx(covered["namedScores"]["pass_hat_k"])


def test_reliability_report_labels_thin_evidence(fake_target: Target, tmp_path: Path) -> None:
    de = pytest.importorskip("forge.integrations.deepeval")
    store = _collect(fake_target, tmp_path)
    cases = load_run_cases(store.dir, ARGUS)
    text = de.reliability_report(
        cases,
        repeat=1,
        min_cases=fake_target.min_cases,
        thresholds=fake_target.thresholds,
        time_budget_s=fake_target.time_budget_s,
        stages=[stage.name for stage in fake_target.stages],
    )
    assert "insufficient evidence" in text
    assert "ollama/good discover:" in text
    loaded = de.load_test_cases(store.dir, ARGUS)
    discover = next(case for case in loaded if case.metadata["forge"]["stage"] == "discover")
    assert "CI [" in discover.metadata["forge"]["reason"]


def test_discovery_assertion_fails_when_a_later_trial_misses() -> None:
    payload = {
        "model": "m",
        "thresholds": {"flow_recall": 0.75},
        "min_cases": {},
        "repeat": 2,
        "cases": [
            {
                "model": "m",
                "fixture": "shop",
                "stage": "discover",
                "case": "flows",
                "trial": trial,
                "outcome": "ok",
                "metric": "discovery_coverage",
                "score": 1.0 if trial == 0 else 0.0,
                "passed": trial == 0,
                "reason": "found 4/4 flows" if trial == 0 else "found 0/4 flows",
            }
            for trial in (0, 1)
        ],
    }
    result = pf.discovery_coverage(json.dumps(payload))
    assert result["pass"] is False
    assert result["score"] == pytest.approx(0.5)
    assert "evidence unchecked" in result["reason"]


def test_deepeval_report_counts_generation_call_time() -> None:
    de = pytest.importorskip("forge.integrations.deepeval")
    from forge.cases import SPEC_EXECUTABILITY, EvalCase

    cases = [
        EvalCase(
            id=f"m|shop|generate|spec-{i}|{trial}",
            model="m",
            fixture="shop",
            stage="generate",
            case=f"spec-{i}",
            trial=trial,
            outcome="passed",
            metric=SPEC_EXECUTABILITY,
            score=1.0,
            passed=True,
            reason="ok",
            input="",
            output="",
            expected="",
            usage={"seconds": 1.0},
        )
        for i in range(30)
        for trial in range(5)
    ]
    kwargs = {
        "repeat": 5,
        "min_cases": {"spec_executability": 30},
        "thresholds": {"healthy_pass_rate": 0.6},
        "time_budget_s": {"generate": 600.0},
        "stages": ["generate"],
    }
    slow = de.reliability_report(cases, call_latencies={("m", "generate"): [800.0]}, **kwargs)
    assert "does not qualify" in slow and "p95 latency" in slow
    assert "qualifies" in de.reliability_report(cases, **kwargs)


def test_promptfoo_provider_reports_errors_instead_of_raising() -> None:
    config = {"config": {"target": "/nonexistent", "model": "m"}}
    out = pf.call_api("x", config, {"vars": {"fixture": "f", "stage": "heal"}})
    assert "error" in out
