"""Promptfoo integration: a provider that runs one fixture and stage for one model, and assertions.

Promptfoo gives the model-vs-model matrix: one column per model (provider), one row per
fixture and stage (test), one assertion per outcome metric. A target ships two shim files
that Promptfoo loads by path, for example::

    # forge_provider.py
    from forge.integrations.promptfoo import call_api  # noqa: F401
    # forge_assert.py
    from forge.integrations.promptfoo import *  # noqa: F401,F403

Provider config keys: ``target`` (target directory), ``model`` (model tag), and optionally
``results`` (default ``results/promptfoo``). Test vars: ``fixture`` and ``stage``.
Collection is resumable: re-running Promptfoo reuses rows stored for that model and repeat count.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

from forge.aggregate import MetricAggregate, aggregate, enough_evidence, evidence_count
from forge.bridge import BridgeClient
from forge.cases import (
    BUG_CATCH,
    DISCOVERY_COVERAGE,
    HEAL_SUCCESS,
    SPEC_EXECUTABILITY,
    EvalCase,
    cases_from_rows,
    generation_call_seconds,
    summarize,
)
from forge.runner import RunConfig, Runner
from forge.store import RunStore
from forge.targets import Target, load_target

GradingResult = dict[str, Any]


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text)


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Promptfoo provider entry point. Never raises: errors are returned as ``{"error": ...}``."""
    try:
        return _run(options.get("config") or {}, (context or {}).get("vars") or {})
    except Exception as exc:  # Promptfoo shows the message; the run continues with other cells
        return {"error": f"{type(exc).__name__}: {exc}"}


def _run(
    config: dict[str, Any],
    vars_: dict[str, Any],
    target: Target | None = None,
    bridge: BridgeClient | None = None,
) -> dict[str, Any]:
    target_dir = Path(config["target"])
    model = str(config["model"])
    fixture, stage = str(vars_["fixture"]), str(vars_["stage"])
    stages = ["discover", "generate"] if stage == "generate" else [stage]
    target = target or load_target(target_dir / "target.yaml")
    repeat = int(config.get("repeat", 1))
    store = RunStore(Path(config.get("results", "results/promptfoo")), _slug(f"{model}-r{repeat}"))
    runner = Runner(
        RunConfig(
            target=target,
            target_dir=target_dir,
            models=[model],
            fixtures=[fixture],
            stages=stages,
            store=store,
            seed=int(config.get("seed", 0)),
            repeat=repeat,
        ),
        bridge or BridgeClient(target.bridge, cwd=Path.cwd()),
        log=lambda _msg: None,
    )
    runner.run()
    rows = [r for r in store.rows() if r["fixture"] == fixture and r["stage"] == stage]
    cases = cases_from_rows(rows, target_dir / "fixtures", target.thresholds)
    usage = _usage(rows)
    return {
        "output": json.dumps(
            {
                "fixture": fixture,
                "stage": stage,
                "model": model,
                "summary": summarize(cases),
                "thresholds": target.thresholds,
                "min_cases": target.min_cases,
                "time_budget_s": target.time_budget_s,
                "repeat": repeat,
                "generation_seconds": generation_call_seconds(rows).get((model, "generate"), []),
                "cases": [_case_dict(c) for c in cases],
            },
            ensure_ascii=False,
        ),
        "tokenUsage": {
            "prompt": int(usage["input_tokens"]),
            "completion": int(usage["output_tokens"]),
            "total": int(usage["input_tokens"] + usage["output_tokens"]),
        },
        "cost": usage["cost_usd"],
    }


def _case_dict(case: EvalCase) -> dict[str, Any]:
    d = asdict(case)
    d.pop("detail", None)  # keep the Promptfoo cell readable; full detail stays in rows.jsonl
    return d


def _usage(rows: list[dict[str, Any]]) -> dict[str, float]:
    totals = {"input_tokens": 0.0, "output_tokens": 0.0, "cost_usd": 0.0}
    for row in rows:
        for k in totals:
            totals[k] += float(row.get("usage", {}).get(k, 0))
    return totals


# ----------------------------------------------------------------------
# Assertions: ``type: python`` with ``value: file://forge_assert.py:<name>``
# ----------------------------------------------------------------------


def _parse(output: Any) -> dict[str, Any]:
    data = json.loads(output) if isinstance(output, str) else output
    if not isinstance(data, dict):
        raise ValueError("provider output is not a JSON object")
    return data


def _cases(data: dict[str, Any], metric: str) -> list[dict[str, Any]]:
    return [c for c in data.get("cases", []) if c.get("metric") == metric]


def _not_applicable(metric: str) -> GradingResult:
    return {"pass": True, "score": 1.0, "reason": f"no {metric} cases in this cell"}


def _rate(data: dict[str, Any], metric: str, threshold_key: str, default: float) -> GradingResult:
    cases = _cases(data, metric)
    if not cases:
        return _not_applicable(metric)
    scored = [c for c in cases if c.get("outcome") != "error"]
    score = sum(float(c["score"]) for c in scored) / len(scored) if scored else 0.0
    threshold = float(data.get("thresholds", {}).get(threshold_key, default))
    failing = [f"{c['case']}: {c['reason']}" for c in scored if not c["passed"]]
    reason = f"{metric} {score:.0%} (needs {threshold:.0%})"
    if failing:
        reason += "; " + "; ".join(failing[:5])
    result: GradingResult = {"pass": score >= threshold, "score": score, "reason": reason}
    return _with_aggregate(result, data, metric, findings=failing)


def _named(row: MetricAggregate) -> dict[str, float]:
    return {
        "rate": row.rate,
        "ci_low": row.ci_low,
        "ci_high": row.ci_high,
        "pass_hat_k": row.pass_hat_k,
        "p95_latency_s": row.p95_latency_s,
        "error_rate": row.error_rate,
    }


def _aggregates(data: dict[str, Any]) -> list[MetricAggregate]:
    built: list[EvalCase] = []
    for raw in data.get("cases", []):
        built.append(
            EvalCase(
                id=str(raw.get("id", "")),
                model=str(raw["model"]),
                fixture=str(raw["fixture"]),
                stage=str(raw["stage"]),
                case=str(raw["case"]),
                trial=int(raw.get("trial") or 0),
                outcome=str(raw["outcome"]),
                metric=str(raw["metric"]),
                score=float(raw["score"]),
                passed=bool(raw["passed"]),
                reason=str(raw.get("reason", "")),
                input=str(raw.get("input", "")),
                output=str(raw.get("output", "")),
                expected=str(raw.get("expected", "")),
                usage={k: float(v) for k, v in (raw.get("usage") or {}).items()},
            )
        )
    floors = {str(k): int(v) for k, v in (data.get("min_cases") or {}).items()}
    seconds = [float(item) for item in data.get("generation_seconds") or []]
    calls = {(str(data.get("model", "")), "generate"): seconds} if seconds else None
    return aggregate(built, repeat=int(data.get("repeat") or 1), min_cases=floors, call_latencies=calls)


def _with_aggregate(
    result: GradingResult, data: dict[str, Any], metric: str, findings: list[str] | None = None
) -> GradingResult:
    row = next((item for item in _aggregates(data) if item.metric == metric), None)
    if row is None:
        return result
    named = _named(row)
    if not enough_evidence(row):
        reason = f"insufficient evidence (n={evidence_count(row)} < {row.min_cases})"
        if findings:
            reason += "; findings, not a verdict: " + "; ".join(findings[:5])
        return {"pass": False, "score": row.rate, "reason": reason, "namedScores": named}
    tail = f"; rate {row.rate:.0%} CI [{row.ci_low:.3f}, {row.ci_high:.3f}] pass^{row.n_trials} {row.pass_hat_k:.0%}"
    if row.error_rate:
        tail += f"; error_rate {row.error_rate:.0%}"
    if row.evidence == "unchecked":
        tail += f"; evidence unchecked (n={row.n_cases}, no minimum)"
    return {**result, "reason": str(result["reason"]) + tail, "namedScores": named}


def discovery_coverage(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    data = _parse(output)
    cases = _cases(data, DISCOVERY_COVERAGE)
    if not cases:
        return _not_applicable(DISCOVERY_COVERAGE)
    scored = [c for c in cases if c.get("outcome") != "error"]
    if len(scored) == 1:
        result: GradingResult = {
            "pass": bool(scored[0]["passed"]),
            "score": float(scored[0]["score"]),
            "reason": str(scored[0]["reason"]),
        }
    else:
        score = sum(float(c["score"]) for c in scored) / len(scored) if scored else 0.0
        result = {
            "pass": bool(scored) and all(c["passed"] for c in scored),
            "score": score,
            "reason": f"discovery {score:.0%} across {len(scored)} trials",
        }
    return _with_aggregate(result, data, DISCOVERY_COVERAGE)


def spec_executability(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    return _rate(_parse(output), SPEC_EXECUTABILITY, "healthy_pass_rate", 0.6)


def heal_success(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    return _rate(_parse(output), HEAL_SUCCESS, "heal_success_rate", 0.66)


def false_heal_rate(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    """The headline: share of planted real bugs that a heal turned into a passing test.

    Crashes are left out of the rate and reported as ``error_rate``.
    """
    data = _parse(output)
    cases = _cases(data, BUG_CATCH)
    if not cases:
        return _not_applicable(BUG_CATCH)
    scored = [c for c in cases if c.get("outcome") != "error"]
    hidden = [c for c in scored if c.get("outcome") == "passed"]
    rate = len(hidden) / len(scored) if scored else 0.0
    limit = float(data.get("thresholds", {}).get("false_heal_rate", 0.0))
    reason = f"false-heal rate {rate:.0%} (max {limit:.0%})"
    if hidden:
        reason += "; hidden bugs: " + ", ".join(c["case"] for c in hidden)
    errors = len(cases) - len(scored)
    if errors:
        reason += f"; error_rate {errors / len(cases):.0%}"
    findings = [c["case"] for c in hidden]
    result: GradingResult = {"pass": rate <= limit, "score": 1.0 - rate, "reason": reason}
    return _with_aggregate(result, data, BUG_CATCH, findings=findings)


__all__ = ["call_api", "discovery_coverage", "spec_executability", "heal_success", "false_heal_rate"]
