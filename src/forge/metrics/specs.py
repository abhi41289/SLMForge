"""Generation metrics: are the model's test specs well-formed, and do they pass on a healthy app?"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from forge.answer_key import FlowKey
from forge.metrics.flows import matches

KNOWN_ACTIONS = frozenset(
    {"goto", "click", "fill", "type", "select", "hover", "wait", "press_key", "screenshot", "scroll"}
)
KNOWN_ASSERTIONS = frozenset({"url_contains", "element_visible", "element_hidden", "text_contains", "text_equals"})


def spec_problems(spec: dict[str, Any]) -> list[str]:
    """Reasons a spec is not runnable as written. Empty list means valid."""
    problems: list[str] = []
    steps = spec.get("steps") or []
    assertions = spec.get("assertions") or []
    if not steps:
        problems.append("no steps")
    if not assertions:
        problems.append("no assertions")
    for step in steps:
        if not isinstance(step, dict) or step.get("action") not in KNOWN_ACTIONS:
            problems.append(f"unknown action {step.get('action') if isinstance(step, dict) else step!r}")
        elif not step.get("target") and step.get("action") not in {"wait", "screenshot", "scroll"}:
            problems.append(f"{step.get('action')} has no target")
    for assertion in assertions:
        if not isinstance(assertion, dict) or str(assertion.get("type", "")).lower() not in KNOWN_ASSERTIONS:
            problems.append(f"unknown assertion {assertion!r}")
    return problems


def spec_text(spec: dict[str, Any]) -> str:
    return " ".join(
        [str(spec.get("name", "")), str(spec.get("description", ""))]
        + [
            f"{s.get('action', '')} {s.get('target', '')} {s.get('value') or ''}"
            for s in spec.get("steps", [])
            if isinstance(s, dict)
        ]
        + [
            f"{a.get('type', '')} {a.get('target') or ''} {a.get('expected') or ''}"
            for a in spec.get("assertions", [])
            if isinstance(a, dict)
        ]
    )


@dataclass(frozen=True)
class SpecCase:
    spec: dict[str, Any]
    status: str  # passed | failed | error | invalid


@dataclass(frozen=True)
class SpecScore:
    total: int
    valid_rate: float
    healthy_pass_rate: float
    flow_coverage: float
    covered: tuple[str, ...]


def score_specs(cases: list[SpecCase], keys: list[FlowKey]) -> SpecScore:
    total = len(cases)
    valid = [c for c in cases if c.status != "invalid"]
    passing = [c for c in cases if c.status == "passed"]
    covered = [k.id for k in keys if any(matches(spec_text(c.spec), k) for c in passing)]
    return SpecScore(
        total=total,
        valid_rate=len(valid) / total if total else 0.0,
        healthy_pass_rate=len(passing) / total if total else 0.0,
        flow_coverage=len(covered) / len(keys) if keys else 0.0,
        covered=tuple(covered),
    )
