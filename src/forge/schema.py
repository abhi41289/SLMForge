"""Result row and run manifest schemas (v1).

Every row and manifest written by ``forge run`` is validated here before it hits disk.
Rows from the first live run (no ``schema_version``) still load: they are treated as
v0 with ``trial=0``.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SCHEMA_VERSION = 1

Outcome = Literal["ok", "passed", "failed", "invalid", "error"]
OUTCOMES: frozenset[str] = frozenset({"ok", "passed", "failed", "invalid", "error"})


class UsageBlock(BaseModel):
    model_config = ConfigDict(extra="allow")

    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0


class ResultRow(BaseModel):
    """One scored unit: (model, fixture, stage, case[, trial])."""

    model_config = ConfigDict(extra="allow")

    model: str
    fixture: str
    stage: str
    case: str
    outcome: Outcome
    detail: dict[str, Any] = Field(default_factory=dict)
    usage: UsageBlock = Field(default_factory=UsageBlock)
    at: str = ""
    schema_version: int = SCHEMA_VERSION
    trial: int = 0

    @field_validator("outcome", mode="before")
    @classmethod
    def _known_outcome(cls, value: object) -> object:
        if isinstance(value, str) and value not in OUTCOMES:
            raise ValueError(f"unknown outcome {value!r}; expected one of {sorted(OUTCOMES)}")
        return value


class ModelMeta(BaseModel):
    """Filled by P3-5 from Ollama /api/show; nulls are allowed until then."""

    model_config = ConfigDict(extra="allow")

    quant: str | None = None
    context_length: int | None = None
    temperature: float | None = None
    digest: str | None = None
    parameter_size: str | None = None


class RuntimeInfo(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = "unknown"
    version: str | None = None


class RunManifest(BaseModel):
    """Reproducibility block for a whole ``forge run``."""

    model_config = ConfigDict(extra="allow")

    run_id: str
    forge_version: str
    schema_version: int = SCHEMA_VERSION
    started_at: str | None = None
    finished_at: str | None = None
    status: str | None = None
    target: dict[str, Any] = Field(default_factory=dict)
    models: list[str] = Field(default_factory=list)
    models_meta: dict[str, ModelMeta] = Field(default_factory=dict)
    stages: list[str] = Field(default_factory=list)
    fixtures: dict[str, Any] = Field(default_factory=dict)
    budget_usd: float | None = None
    spent_usd: float | None = None
    thresholds: dict[str, float] = Field(default_factory=dict)
    seed: int = 0
    repeat: int = 1  # number of trials per case (``forge run --repeat k``)
    machine: dict[str, Any] = Field(default_factory=dict)
    runtime: RuntimeInfo = Field(default_factory=RuntimeInfo)
    prompt_version: str | None = None  # target pin SHA when the target is a git pin


def normalize_row(raw: dict[str, Any]) -> dict[str, Any]:
    """Load a stored row. Missing schema_version ⇒ v0 defaults (trial 0)."""
    data = dict(raw)
    if "schema_version" not in data:
        data["schema_version"] = 0
    data.setdefault("trial", 0)
    data.setdefault("detail", {})
    data.setdefault("usage", {})
    data.setdefault("at", "")
    return ResultRow.model_validate(data).model_dump(mode="python")


def validate_row(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate a row about to be written. Always stamps schema_version = 1."""
    data = dict(raw)
    data["schema_version"] = SCHEMA_VERSION
    data.setdefault("trial", 0)
    return ResultRow.model_validate(data).model_dump(mode="python")


def validate_manifest(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate a manifest about to be written. Stamps schema_version = 1."""
    data = dict(raw)
    data["schema_version"] = SCHEMA_VERSION
    data.setdefault("models_meta", {})
    data.setdefault("runtime", {"name": "unknown"})
    return RunManifest.model_validate(data).model_dump(mode="python")


def normalize_manifest(raw: dict[str, Any]) -> dict[str, Any]:
    """Load a stored manifest. Missing schema_version ⇒ v0."""
    data = dict(raw)
    if "schema_version" not in data:
        data["schema_version"] = 0
    data.setdefault("models_meta", {})
    data.setdefault("runtime", {"name": "unknown"})
    return RunManifest.model_validate(data).model_dump(mode="python")
