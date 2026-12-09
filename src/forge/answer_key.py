"""Fixture answer keys: the known-correct answers a run is scored against."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, model_validator

ANSWER_KEY_FILE = "answer_key.yaml"


class FlowKey(BaseModel):
    id: str
    name: str
    critical: bool = False
    match: list[list[str]] = Field(min_length=1)


class Step(BaseModel):
    action: str
    target: str
    value: str | None = None


class Assertion(BaseModel):
    type: str
    target: str | None = None
    expected: str | None = None


class ReferenceSpec(BaseModel):
    id: str
    flow: str
    name: str
    steps: list[Step] = Field(min_length=1)
    assertions: list[Assertion] = Field(min_length=1)

    def render(self, base_url: str) -> dict[str, Any]:
        """Return the spec in the target's TestSpec shape with {base_url} filled in."""
        data = self.model_dump(exclude={"flow"})
        for step in data["steps"]:
            step["target"] = step["target"].replace("{base_url}", base_url)
        return data


class Variant(BaseModel):
    id: str
    kind: Literal["cosmetic", "bug"]
    description: str
    affects: list[str] = Field(min_length=1)


class AnswerKey(BaseModel):
    fixture: str
    version: int
    description: str = ""
    url: str | None = None  # set for external fixtures that are not served locally
    flows: list[FlowKey] = Field(min_length=1)
    specs: list[ReferenceSpec] = Field(default_factory=list)
    variants: list[Variant] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_references(self) -> AnswerKey:
        for kind, ids in (
            ("flow", [f.id for f in self.flows]),
            ("spec", [s.id for s in self.specs]),
            ("variant", [v.id for v in self.variants]),
        ):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            if dupes:
                raise ValueError(f"duplicate {kind} ids {dupes}")
        flow_ids = {f.id for f in self.flows}
        spec_ids = {s.id for s in self.specs}
        for spec in self.specs:
            if spec.flow not in flow_ids:
                raise ValueError(f"spec {spec.id} names unknown flow {spec.flow}")
        for variant in self.variants:
            unknown = set(variant.affects) - spec_ids
            if unknown:
                raise ValueError(f"variant {variant.id} affects unknown specs {sorted(unknown)}")
        if self.variants and self.url:
            raise ValueError("external fixtures (with url) cannot have variants")
        return self

    def spec(self, spec_id: str) -> ReferenceSpec:
        return next(s for s in self.specs if s.id == spec_id)


def load_answer_key(fixture_dir: Path) -> AnswerKey:
    data = yaml.safe_load((fixture_dir / ANSWER_KEY_FILE).read_text(encoding="utf-8"))
    key = AnswerKey.model_validate(data)
    if key.url is None and not (fixture_dir / "site").is_dir():
        raise ValueError(f"{fixture_dir}: local fixture has no site/ directory")
    for variant in key.variants:
        if not (fixture_dir / "variants" / variant.id).is_dir():
            raise ValueError(f"{fixture_dir}: variant {variant.id} has no directory")
    return key


def fixture_hash(fixture_dir: Path) -> str:
    """SHA-256 over every file in the fixture (path + content), stable across machines."""
    digest = hashlib.sha256()
    for path in sorted(p for p in fixture_dir.rglob("*") if p.is_file()):
        digest.update(path.relative_to(fixture_dir).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()
