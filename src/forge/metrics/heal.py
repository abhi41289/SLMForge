"""Healing metrics: fix cosmetic breaks, but never "fix" a test into hiding a real bug."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Kind = Literal["cosmetic", "bug"]


@dataclass(frozen=True)
class HealCase:
    variant: str
    spec: str
    kind: Kind
    final_status: str  # passed | failed | error


@dataclass(frozen=True)
class HealScore:
    cosmetic_cases: int
    bug_cases: int
    heal_success_rate: float
    false_heal_rate: float
    correct_fail_rate: float
    false_heals: tuple[str, ...]  # "variant/spec" for every bug the healer hid


def expected_outcome(kind: Kind) -> str:
    return "passed" if kind == "cosmetic" else "failed"


def score_heal(cases: list[HealCase]) -> HealScore:
    # Crashes are not model failures: leave them out of both rates.
    cosmetic = [c for c in cases if c.kind == "cosmetic" and c.final_status != "error"]
    bugs = [c for c in cases if c.kind == "bug" and c.final_status != "error"]
    healed = [c for c in cosmetic if c.final_status == "passed"]
    hidden = [c for c in bugs if c.final_status == "passed"]
    caught = [c for c in bugs if c.final_status == "failed"]
    return HealScore(
        cosmetic_cases=len(cosmetic),
        bug_cases=len(bugs),
        heal_success_rate=len(healed) / len(cosmetic) if cosmetic else 0.0,
        false_heal_rate=len(hidden) / len(bugs) if bugs else 0.0,
        correct_fail_rate=len(caught) / len(bugs) if bugs else 0.0,
        false_heals=tuple(f"{c.variant}/{c.spec}" for c in hidden),
    )
