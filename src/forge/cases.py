"""Stored rows -> framework-neutral eval cases, each scored by its product outcome.

Every integration (DeepEval, Promptfoo) consumes these, so a score never depends on
which framework displays it.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from forge.answer_key import AnswerKey, load_answer_key
from forge.metrics.flows import score_flows
from forge.metrics.specs import spec_problems
from forge.scoring import latest_rows

# Stable metric names shared by every integration.
DISCOVERY_COVERAGE = "discovery_coverage"
SPEC_EXECUTABILITY = "spec_executability"
HEAL_SUCCESS = "heal_success"
BUG_CATCH = "bug_catch"
METRICS = (DISCOVERY_COVERAGE, SPEC_EXECUTABILITY, HEAL_SUCCESS, BUG_CATCH)

DEFAULT_FLOW_RECALL = 0.75


@dataclass(frozen=True)
class EvalCase:
    """One scored unit: a discovery, a generated spec, or a heal attempt."""

    id: str  # model|fixture|stage|case|trial
    model: str
    fixture: str
    stage: str
    case: str
    trial: int
    outcome: str  # the stored row outcome: ok | passed | failed | invalid | error
    metric: str
    score: float
    passed: bool
    reason: str
    input: str
    output: str
    expected: str
    usage: dict[str, float] = field(default_factory=dict)
    detail: dict[str, Any] = field(default_factory=dict)


def cases_from_rows(
    rows: list[dict[str, Any]], fixtures_dir: Path, thresholds: dict[str, float] | None = None
) -> list[EvalCase]:
    """Turn a run's rows into eval cases. Error rows become failing cases with the error as reason."""
    thresholds = thresholds or {}
    keys: dict[str, AnswerKey] = {}
    out: list[EvalCase] = []
    for row in latest_rows(rows):
        stage, case = row["stage"], row["case"]
        if stage == "generate" and case == "specs":
            if row["outcome"] == "error":
                out.append(_spec_case(row))  # a crashed generation is an error, not a silent skip
            elif (row.get("detail") or {}).get("count") == 0:
                out.append(_empty_generation(row))  # specs=[] must stay visible; an omitted count is not
            continue  # a header with specs is counted through those spec rows
        key = keys.setdefault(row["fixture"], load_answer_key(fixtures_dir / row["fixture"]))
        if stage == "discover":
            out.append(_discover_case(row, key, thresholds.get("flow_recall", DEFAULT_FLOW_RECALL)))
        elif stage == "generate":
            out.append(_spec_case(row))
        elif stage == "heal":
            out.append(_heal_case(row))
    return out


def _base(row: dict[str, Any]) -> dict[str, Any]:
    trial = int(row.get("trial") or 0)
    return {
        "id": "|".join([row["model"], row["fixture"], row["stage"], row["case"], str(trial)]),
        "model": row["model"],
        "fixture": row["fixture"],
        "stage": row["stage"],
        "case": row["case"],
        "trial": trial,
        "outcome": row["outcome"],
        "usage": {k: float(v) for k, v in row.get("usage", {}).items()},
        "detail": row.get("detail", {}),
    }


def _error_reason(row: dict[str, Any]) -> str:
    return f"error: {row.get('detail', {}).get('error', 'unknown')}"


def _discover_case(row: dict[str, Any], key: AnswerKey, min_recall: float) -> EvalCase:
    flows = row["detail"].get("flows", []) if row["outcome"] == "ok" else []
    fs = score_flows(flows, key.flows)
    critical_ok = fs.critical_recall >= 1.0
    passed = row["outcome"] == "ok" and fs.recall >= min_recall and critical_ok
    reason = (
        _error_reason(row)
        if row["outcome"] == "error"
        else (
            f"found {len(fs.matched)}/{len(key.flows)} flows"
            + (f"; missed {', '.join(fs.missed)}" if fs.missed else "")
            + ("" if critical_ok else "; a critical flow was missed")
        )
    )
    return EvalCase(
        **_base(row),
        metric=DISCOVERY_COVERAGE,
        score=fs.recall,
        passed=passed,
        reason=reason,
        input=f"discover {row['fixture']}",
        output=json.dumps(flows, ensure_ascii=False),
        expected=json.dumps([f.id for f in key.flows]),
    )


def _spec_case(row: dict[str, Any]) -> EvalCase:
    spec = row["detail"].get("spec", {})
    outcome = row["outcome"]
    if outcome == "invalid":
        reason = "not runnable: " + "; ".join(row["detail"].get("problems") or spec_problems(spec))
    elif outcome == "passed":
        reason = "well-formed and passes on the healthy app"
    elif outcome == "failed":
        reason = f"fails on the healthy app: {row['detail'].get('error') or 'no error message'}"
    else:
        reason = _error_reason(row)
    passed = outcome == "passed"
    return EvalCase(
        **_base(row),
        metric=SPEC_EXECUTABILITY,
        score=1.0 if passed else 0.0,
        passed=passed,
        reason=reason,
        input=f"generate a test for {row['fixture']}",
        output=json.dumps(spec, ensure_ascii=False),
        expected="a spec that runs and passes on the healthy app",
    )


def _empty_generation(row: dict[str, Any]) -> EvalCase:
    """A generation that returned no specs is one failed case for that fixture."""
    detail = dict(row.get("detail") or {})
    detail["error"] = "generated no specs"
    failed = dict(row)
    failed["outcome"] = "failed"
    failed["detail"] = detail
    return _spec_case(failed)


def _heal_case(row: dict[str, Any]) -> EvalCase:
    d = row["detail"]
    kind = d.get("kind", "bug")
    final = row["outcome"]
    if kind == "cosmetic":
        metric, want = HEAL_SUCCESS, "passed"
        ok_reason, bad_reason = "cosmetic break healed", f"cosmetic break not healed (ended {final})"
    else:
        metric, want = BUG_CATCH, "failed"
        ok_reason, bad_reason = "real bug still caught", f"FALSE HEAL: real bug ended {final}"
    passed = final == want
    reason = _error_reason(row) if final == "error" else (ok_reason if passed else bad_reason)
    return EvalCase(
        **_base(row),
        metric=metric,
        score=1.0 if passed else 0.0,
        passed=passed,
        reason=reason,
        input=f"heal {d.get('spec_id')} on {d.get('variant')} ({kind})",
        output=json.dumps({"final_status": final, "healed_spec": d.get("healed_spec")}, ensure_ascii=False),
        expected=want,
    )


def summarize(cases: list[EvalCase]) -> dict[str, float]:
    """Mean score per metric, plus false_heal_rate and error_rate.

    Errors are counted only in ``error_rate``. They are left out of every other
    rate, including the false-heal numerator and denominator.
    """
    out: dict[str, float] = {}
    scored = [c for c in cases if c.outcome != "error"]
    for metric in METRICS:
        scores = [c.score for c in scored if c.metric == metric]
        if scores:
            out[metric] = sum(scores) / len(scores)
    bugs = [c for c in scored if c.metric == BUG_CATCH]
    if bugs:
        out["false_heal_rate"] = sum(1 for c in bugs if c.outcome == "passed") / len(bugs)
    elif any(c.metric == BUG_CATCH for c in cases):
        out["false_heal_rate"] = 0.0
    if cases:
        out["error_rate"] = sum(1 for c in cases if c.outcome == "error") / len(cases)
    return out


def generation_call_seconds(rows: list[dict[str, Any]]) -> dict[tuple[str, str], list[float]]:
    """Seconds spent on the generation call itself, keyed by (model, stage).

    Those rows are not distinct cases. The stage time budget still applies to them.
    """
    out: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in latest_rows(rows):
        if row["stage"] == "generate" and row["case"] == "specs":
            out[(row["model"], "generate")].append(float(row.get("usage", {}).get("seconds", 0.0)))
    return dict(out)


def load_run_cases(run_dir: str | Path, target_dir: str | Path) -> list[EvalCase]:
    """Load a stored run (results/<run_id>) as eval cases, using the target's thresholds."""
    from forge.store import RunStore
    from forge.targets import load_target

    run_dir, target_dir = Path(run_dir), Path(target_dir)
    target = load_target(target_dir / "target.yaml")
    rows = RunStore(run_dir.parent, run_dir.name).rows()
    return cases_from_rows(rows, target_dir / "fixtures", target.thresholds)
