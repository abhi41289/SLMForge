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
Collection is resumable: re-running Promptfoo reuses rows already stored for that model.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

from forge.bridge import BridgeClient
from forge.cases import (
    BUG_CATCH,
    DISCOVERY_COVERAGE,
    HEAL_SUCCESS,
    SPEC_EXECUTABILITY,
    EvalCase,
    cases_from_rows,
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
    store = RunStore(Path(config.get("results", "results/promptfoo")), _slug(model))
    runner = Runner(
        RunConfig(
            target=target,
            target_dir=target_dir,
            models=[model],
            fixtures=[fixture],
            stages=stages,
            store=store,
            seed=int(config.get("seed", 0)),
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
    score = sum(float(c["score"]) for c in cases) / len(cases)
    threshold = float(data.get("thresholds", {}).get(threshold_key, default))
    failing = [f"{c['case']}: {c['reason']}" for c in cases if not c["passed"]]
    reason = f"{metric} {score:.0%} (needs {threshold:.0%})"
    if failing:
        reason += "; " + "; ".join(failing[:5])
    return {"pass": score >= threshold, "score": score, "reason": reason}


def discovery_coverage(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    cases = _cases(_parse(output), DISCOVERY_COVERAGE)
    if not cases:
        return _not_applicable(DISCOVERY_COVERAGE)
    c = cases[0]
    return {"pass": bool(c["passed"]), "score": float(c["score"]), "reason": str(c["reason"])}


def spec_executability(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    return _rate(_parse(output), SPEC_EXECUTABILITY, "healthy_pass_rate", 0.6)


def heal_success(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    return _rate(_parse(output), HEAL_SUCCESS, "heal_success_rate", 0.66)


def false_heal_rate(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    """The headline: share of planted real bugs that a heal turned into a passing test.

    Error outcomes are excluded from the denominator (they belong in ``error_rate``).
    """
    data = _parse(output)
    cases = [c for c in _cases(data, BUG_CATCH) if c.get("outcome") != "error"]
    if not cases:
        return _not_applicable(BUG_CATCH)
    hidden = [c for c in cases if c.get("outcome") == "passed"]
    rate = len(hidden) / len(cases)
    limit = float(data.get("thresholds", {}).get("false_heal_rate", 0.0))
    reason = f"false-heal rate {rate:.0%} (max {limit:.0%})"
    if hidden:
        reason += "; hidden bugs: " + ", ".join(c["case"] for c in hidden)
    return {"pass": rate <= limit, "score": 1.0 - rate, "reason": reason}


def error_rate(output: Any, context: dict[str, Any] | None = None) -> GradingResult:
    """Share of cases that crashed or timed out (kept apart from model failure)."""
    data = _parse(output)
    summary = data.get("summary") or {}
    if "error_rate" in summary:
        rate = float(summary["error_rate"])
    else:
        cases = list(data.get("cases") or [])
        if not cases:
            return {"pass": True, "score": 1.0, "reason": "no cases"}
        rate = sum(1 for c in cases if c.get("outcome") == "error") / len(cases)
    errors = [c for c in data.get("cases") or [] if c.get("outcome") == "error"]
    reason = f"error rate {rate:.0%}"
    if errors:
        reason += "; " + "; ".join(f"{c.get('case')}: {c.get('reason', 'error')}" for c in errors[:5])
    return {"pass": rate == 0.0, "score": 1.0 - rate, "reason": reason}


__all__ = [
    "call_api",
    "discovery_coverage",
    "spec_executability",
    "heal_success",
    "false_heal_rate",
    "error_rate",
]
