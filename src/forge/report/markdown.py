"""Render a run as a one-page Markdown report a QA lead can read."""

from __future__ import annotations

from typing import Any

from forge.scoring import ModelScores, latest_rows, passes

METRIC_LABELS = {
    "flow_recall": "Flow recall",
    "critical_flow_recall": "Critical flow recall",
    "flow_precision": "Flow precision",
    "valid_spec_rate": "Valid spec rate",
    "healthy_pass_rate": "Healthy pass rate",
    "flow_coverage": "Flow coverage",
    "heal_success_rate": "Heal success",
    "false_heal_rate": "False-heal rate (lower is better)",
    "correct_fail_rate": "Correct-fail rate",
}
STAGE_METRICS = {
    "discover": ["flow_recall", "critical_flow_recall", "flow_precision"],
    "generate": ["valid_spec_rate", "healthy_pass_rate", "flow_coverage"],
    "heal": ["heal_success_rate", "false_heal_rate", "correct_fail_rate"],
}


def _pct(v: float) -> str:
    return f"{v * 100:.0f}%"


def _verdict(metrics: dict[str, float], names: list[str], thresholds: dict[str, float]) -> str:
    checked = [(n, metrics[n]) for n in names if n in metrics and n in thresholds]
    if not any(n in metrics for n in names):
        return "not run"
    if not checked:
        return "no threshold"
    return "pass" if all(passes(n, v, thresholds[n]) for n, v in checked) else "fail"


def render(manifest: dict[str, Any], scores: dict[str, ModelScores], rows: list[dict[str, Any]]) -> str:
    thresholds: dict[str, float] = manifest.get("thresholds", {})
    target = manifest.get("target", {})
    stages = [s for s in ("discover", "generate", "heal") if s in manifest.get("stages", [])]
    lines: list[str] = []
    title = f"{target.get('name', 'target').title()} model evaluation"
    lines += [
        f"# {title}",
        "",
        f"Run `{manifest['run_id']}` · {manifest.get('started_at', '')} · status: {manifest.get('status', 'running')}",
        "",
    ]

    # Headline
    lines += ["## Which model can run which stage", ""]
    lines += ["| Model | " + " | ".join(s.title() for s in stages) + " | Cost (USD) |"]
    lines += ["| --- | " + " | ".join("---" for _ in stages) + " | ---: |"]
    for model, ms in scores.items():
        m = ms.metrics()
        cells = [_verdict(m, STAGE_METRICS[s], thresholds) for s in stages]
        cost = sum(u.get("cost_usd", 0.0) for u in ms.usage.values())
        lines.append(f"| `{model}` | " + " | ".join(cells) + f" | {cost:.4f} |")
    lines += [
        "",
        "Thresholds are provisional until agreed with QA leads: "
        + ", ".join(
            f"{METRIC_LABELS.get(k, k)} {'≤' if k == 'false_heal_rate' else '≥'} {_pct(v)}"
            for k, v in thresholds.items()
        )
        + ".",
        "",
    ]

    # False heals first: the failure a QA lead cares about most.
    if "heal" in stages:
        hidden = [(model, fx, fh) for model, ms in scores.items() for fx, h in ms.heal.items() for fh in h.false_heals]
        lines += ["## False heals", ""]
        if hidden:
            lines += [
                'A false heal is a real bug that the healer "fixed" the test to accept. Each one would ship a bug.',
                "",
            ]
            lines += [f"- `{model}` on {fx}: {case}" for model, fx, case in hidden]
        else:
            lines += ["None. Every planted real bug ended as a failing test."]
        lines.append("")

    # Per-stage detail
    for stage in stages:
        names = STAGE_METRICS[stage]
        lines += [
            f"## {stage.title()}",
            "",
            "| Model | " + " | ".join(METRIC_LABELS[n] for n in names) + " | Seconds | Tokens in/out |",
        ]
        lines += ["| --- | " + " | ".join("---:" for _ in names) + " | ---: | ---: |"]
        for model, ms in scores.items():
            m = ms.metrics()
            u = ms.usage.get(stage, {})
            vals = [_pct(m[n]) if n in m else "–" for n in names]
            lines.append(
                f"| `{model}` | "
                + " | ".join(vals)
                + f" | {u.get('seconds', 0):.0f} | {int(u.get('input_tokens', 0))}/{int(u.get('output_tokens', 0))} |"
            )
        if stage == "discover":
            missed = [
                f"`{model}` on {fx}: {', '.join(s.missed)}"
                for model, ms in scores.items()
                for fx, s in ms.flows.items()
                if s.missed
            ]
            if missed:
                lines += ["", "Missed flows:", *[f"- {x}" for x in missed]]
        lines.append("")

    # Worst failures with evidence
    lines += ["## Worst failures", ""]
    worst = _worst(latest_rows(rows))
    if worst:
        for row in worst:
            lines.append(
                f"- **`{row['model']}` · {row['fixture']} · {row['stage']} · {row['case']}**: {_evidence(row)}"
            )
    else:
        lines.append("None recorded.")
    lines.append("")

    errors = [r for ms in scores.values() for r in ms.errors]
    if errors:
        lines += ["## Errors", "", f"{len(errors)} bridge calls failed and were scored as misses.", ""]
        lines += [
            f"- `{r['model']}` · {r['fixture']} · {r['stage']} · {r['case']}: {str(r['detail'].get('error', ''))[:200]}"
            for r in errors[:10]
        ]
        lines.append("")

    # Reproducibility
    lines += ["## Reproduce", "", "| Field | Value |", "| --- | --- |"]
    pin = target.get("pin") or {}
    repro = {
        "Target": f"{target.get('name')} {target.get('version')}",
        "Target pin": f"{pin.get('repo', '')} @ {pin.get('commit', '')}" if pin else "not pinned",
        "Models": ", ".join(f"`{m}`" for m in manifest.get("models", [])),
        "Fixtures": ", ".join(
            f"{k} v{v['version']} ({v['hash'][:12]})" for k, v in manifest.get("fixtures", {}).items()
        ),
        "Machine": ", ".join(f"{k}={v}" for k, v in manifest.get("machine", {}).items()),
        "Seed": str(manifest.get("seed", "")),
        "SLM Forge": str(manifest.get("forge_version", "")),
        "Spent": f"${manifest.get('spent_usd', 0)} of ${manifest.get('budget_usd', 0)} budget",
    }
    lines += [f"| {k} | {v} |" for k, v in repro.items()]
    lines += ["", "Data: fixtures are synthetic or public. No client data.", ""]
    return "\n".join(lines)


def _worst(rows: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    def rank(row: dict[str, Any]) -> int | None:
        d = row["detail"]
        if row["stage"] == "heal" and d.get("kind") == "bug" and row["outcome"] == "passed":
            return 0  # false heal
        if row["stage"] == "heal" and d.get("kind") == "cosmetic" and row["outcome"] != "passed":
            return 1
        if row["stage"] == "generate" and row["outcome"] in {"failed", "invalid"}:
            return 2
        if row["outcome"] == "error":
            return 3
        return None

    ranked = sorted((r for r in rows if rank(r) is not None), key=lambda r: rank(r) or 0)
    return ranked[:limit]


def _evidence(row: dict[str, Any]) -> str:
    d = row["detail"]
    if row["stage"] == "heal":
        fixes = [str(a.get("fix", ""))[:120] for a in d.get("attempts", []) if a.get("fix")]
        what = "hid a real bug" if d.get("kind") == "bug" else "could not heal a cosmetic change"
        return f"{what} ({d.get('variant')}). Fixes tried: {'; '.join(fixes) or 'none'}."
    if row["outcome"] == "invalid":
        return f"invalid spec: {', '.join(d.get('problems', []))}."
    return f"{str(d.get('error') or row['outcome'])[:200]}"
