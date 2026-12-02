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
        stage_metric, err_metric = de.metrics_for(tc)
        info = tc.metadata["forge"]
        assert stage_metric.measure(tc) == info["score"]
        assert stage_metric.is_successful() == info["passed"]
        assert stage_metric.__name__ == info["metric"]
        err_metric.measure(tc)
        assert err_metric.skipped is (not info["is_error"])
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
    assert pf.false_heal_rate(good_heal["output"])["pass"] is True
    bad = pf.false_heal_rate(sloppy_heal["output"])
    assert bad["pass"] is False and bad["score"] == 0.0 and "b1-wrong-total/s-cart" in bad["reason"]
    assert pf.heal_success(good_heal["output"])["pass"] is True
    assert pf.discovery_coverage(good_heal["output"])["reason"].startswith("no ")  # not applicable here

    gen = cell("ollama/sloppy", "generate")
    data = json.loads(gen["output"])
    assert {c["stage"] for c in data["cases"]} == {"generate"}
    assert pf.spec_executability(gen["output"])["pass"] is False
    assert gen["tokenUsage"]["total"] > 0

    disc = cell("ollama/good", "discover")
    assert pf.discovery_coverage(disc["output"]) == {
        "pass": True,
        "score": 1.0,
        "reason": "found 4/4 flows",
    }


def test_promptfoo_provider_reports_errors_instead_of_raising() -> None:
    config = {"config": {"target": "/nonexistent", "model": "m"}}
    out = pf.call_api("x", config, {"vars": {"fixture": "f", "stage": "heal"}})
    assert "error" in out


def test_error_rate_visible_in_integrations() -> None:
    de = pytest.importorskip("forge.integrations.deepeval")
    from forge.cases import cases_from_rows, summarize

    rows = [
        {
            "model": "m",
            "fixture": "shop-lite",
            "stage": "heal",
            "case": "b1-wrong-total/s-cart",
            "outcome": "error",
            "detail": {"kind": "bug", "variant": "b1-wrong-total", "spec_id": "s-cart", "error": "boom"},
            "usage": {},
        },
        {
            "model": "m",
            "fixture": "shop-lite",
            "stage": "heal",
            "case": "b2-checkout-broken/s-checkout",
            "outcome": "failed",
            "detail": {"kind": "bug", "variant": "b2-checkout-broken", "spec_id": "s-checkout"},
            "usage": {},
        },
    ]
    cases = cases_from_rows(rows, ARGUS / "fixtures")
    summary = summarize(cases)
    assert summary["error_rate"] > 0
    assert summary["false_heal_rate"] == 0.0

    payload = json.dumps({"summary": summary, "cases": [c.__dict__ for c in cases], "thresholds": {}})
    err = pf.error_rate(payload)
    assert err["pass"] is False and err["score"] < 1.0 and "error rate" in err["reason"]
    assert pf.false_heal_rate(payload)["pass"] is True

    tc = de.to_test_case(cases[0])
    _, err_metric = de.metrics_for(tc)
    assert err_metric.measure(tc) == 0.0
    assert not err_metric.is_successful()
