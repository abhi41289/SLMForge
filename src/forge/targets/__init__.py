"""App target definitions: load and validate targets/<app>/target.yaml."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

STAGES = ("discover", "generate", "heal")


class ModelSlot(BaseModel):
    env: str
    candidates: list[str] = Field(default_factory=list)


class Bridge(BaseModel):
    command: list[str] = Field(min_length=1)
    setup: list[list[str]] = Field(default_factory=list)
    timeout_s: int = 900


class Stage(BaseModel):
    name: str
    metrics: list[str] = Field(min_length=1)


class Pin(BaseModel):
    repo: str
    commit: str


class Target(BaseModel):
    name: str
    version: str
    pin: Pin | None = None
    start: str = ""
    bridge: Bridge
    fixture_host: str = "127.0.0.1"
    model_slots: dict[str, ModelSlot] = Field(min_length=1)
    stages: list[Stage] = Field(min_length=1)
    fixtures: list[str] = Field(min_length=1)
    max_pages: int = 10
    max_heal_attempts: int = 3
    budget_usd: float = 5.0
    thresholds: dict[str, float] = Field(default_factory=dict)
    # Distinct cases required before a rate may be called a pass or a fail. Trials do not count.
    min_cases: dict[str, int] = Field(default_factory=dict)
    # Provisional per-call p95 budget, in seconds. Compared by the qualify verdict.
    time_budget_s: dict[str, float] = Field(default_factory=dict)

    def models_env(self, model: str) -> dict[str, str]:
        """Use one model tag for every slot."""
        return {slot.env: model for slot in self.model_slots.values()}


def load_target(path: Path) -> Target:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    target = Target.model_validate(data)
    unknown = {s.name for s in target.stages} - set(STAGES)
    if unknown:
        raise ValueError(f"unknown stages {sorted(unknown)}; known: {STAGES}")
    return target
