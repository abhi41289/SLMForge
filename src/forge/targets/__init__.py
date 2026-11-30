"""App target definitions: load and validate targets/<app>/target.yaml."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class ModelSlot(BaseModel):
    env: str
    candidates: list[str] = Field(min_length=1)


class Stage(BaseModel):
    name: str
    metrics: list[str] = Field(min_length=1)


class Target(BaseModel):
    name: str
    version: str
    start: str
    model_slots: dict[str, ModelSlot]
    stages: list[Stage] = Field(min_length=1)
    fixtures: list[str] = Field(min_length=1)
    budget_usd: float = 5.0


def load_target(path: Path) -> Target:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Target.model_validate(data)
