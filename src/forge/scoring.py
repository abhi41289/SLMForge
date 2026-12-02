"""Turn stored rows into per-model, per-fixture, per-stage scores."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from forge.answer_key import AnswerKey, load_answer_key
from forge.metrics.flows import FlowScore, score_flows
from forge.metrics.heal import HealCase, HealScore, score_heal
from forge.metrics.specs import SpecCase, SpecScore, score_specs

# metric name -> True if lower is better
LOWER_IS_BETTER = {"false_heal_rate": True}


@dataclass
class ModelScores:
    model: str
    flows: dict[str, FlowScore] = field(default_factory=dict)
    specs: dict[str, SpecScore] = field(default_factory=dict)
    heal: dict[str, HealScore] = field(default_factory=dict)
    errors: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, dict[str, float]] = field(default_factory=dict)  # stage -> totals

    def metrics(self) -> dict[str, float]:
        """Metrics averaged over fixtures (each fixture weighted equally)."""
        out: dict[str, float] = {}
        if self.flows:
            out["flow_recall"] = _mean([s.recall for s in self.flows.values()])
            out["critical_flow_recall"] = _mean([s.critical_recall for s in self.flows.values()])
            out["flow_precision"] = _mean([s.precision for s in self.flows.values()])
        if self.specs:
            out["valid_spec_rate"] = _mean([s.valid_rate for s in self.specs.values()])
            out["healthy_pass_rate"] = _mean([s.healthy_pass_rate for s in self.specs.values()])
            out["flow_coverage"] = _mean([s.flow_coverage for s in self.specs.values()])
        heals = [h for h in self.heal.values() if h.cosmetic_cases or h.bug_cases]
        if heals:
            out["heal_success_rate"] = _mean([h.heal_success_rate for h in heals if h.cosmetic_cases])
            out["false_heal_rate"] = _mean([h.false_heal_rate for h in heals if h.bug_cases])
            out["correct_fail_rate"] = _mean([h.correct_fail_rate for h in heals if h.bug_cases])
        return out


def passes(metric: str, value: float, threshold: float) -> bool:
    return value <= threshold if LOWER_IS_BETTER.get(metric) else value >= threshold


def latest_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the last row per (model, fixture, stage, case, trial); resumed runs may retry errors."""
    latest: dict[tuple[str, str, str, str, int], dict[str, Any]] = {}
    for row in rows:
        trial = int(row.get("trial", 0))
        latest[(row["model"], row["fixture"], row["stage"], row["case"], trial)] = row
    return list(latest.values())


def score_run(rows: list[dict[str, Any]], fixtures_dir: Path) -> dict[str, ModelScores]:
    rows = latest_rows(rows)
    keys: dict[str, AnswerKey] = {}
    out: dict[str, ModelScores] = {}
    for row in rows:
        ms = out.setdefault(row["model"], ModelScores(row["model"]))
        totals = ms.usage.setdefault(
            row["stage"], {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "seconds": 0.0}
        )
        for k in totals:
            totals[k] += float(row.get("usage", {}).get(k, 0))
        if row["outcome"] == "error":
            ms.errors.append(row)
    for model, ms in out.items():
        mine = [r for r in rows if r["model"] == model]
        for fixture in sorted({r["fixture"] for r in mine}):
            key = keys.setdefault(fixture, load_answer_key(fixtures_dir / fixture))
            fx = [r for r in mine if r["fixture"] == fixture]
            disc = [r for r in fx if r["stage"] == "discover"]
            if disc:
                flows = disc[0]["detail"].get("flows", []) if disc[0]["outcome"] == "ok" else []
                ms.flows[fixture] = score_flows(flows, key.flows)
            gen = [r for r in fx if r["stage"] == "generate" and r["case"] != "specs"]
            gen_header = [r for r in fx if r["stage"] == "generate" and r["case"] == "specs"]
            if gen or gen_header:
                cases = [SpecCase(r["detail"].get("spec", {}), r["outcome"]) for r in gen]
                ms.specs[fixture] = score_specs(cases, key.flows)
            heal = [r for r in fx if r["stage"] == "heal"]
            if heal:
                ms.heal[fixture] = score_heal(
                    [
                        HealCase(
                            variant=r["detail"]["variant"],
                            spec=r["detail"]["spec_id"],
                            kind=r["detail"]["kind"],
                            final_status=r["outcome"],
                        )
                        for r in heal
                    ]
                )
    return out


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0
