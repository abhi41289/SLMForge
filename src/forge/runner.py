"""Run every stage of a target for every model on every fixture, and store the results."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from forge.answer_key import AnswerKey, fixture_hash, load_answer_key
from forge.bridge import BridgeClient, BridgeError, Usage
from forge.fixture_server import FixtureServer
from forge.metrics.specs import spec_problems
from forge.store import RunStore, machine_info
from forge.targets import Target

Log = Callable[[str], None]


class BudgetExceeded(RuntimeError):
    pass


class RepeatMismatch(RuntimeError):
    pass


class CollectionMismatch(RuntimeError):
    """The stored run was collected under a different pin, seed, or fixture."""


def resolve_repeat(store: RunStore, requested: int | None) -> int:
    """Repeat count for a run. An omitted resume keeps the stored count.

    A new run with no request uses 1. An explicit count that disagrees with the
    stored manifest is refused, so a resume cannot skip trials or relabel them.
    """
    if not store.manifest_path.exists():
        return requested or 1
    stored = int(store.read_manifest().get("repeat") or 1)
    if requested is None:
        return stored
    if requested != stored:
        raise RepeatMismatch(f"stored run used --repeat {stored}; resume with --repeat {stored} or omit --repeat")
    return stored


@dataclass
class RunConfig:
    target: Target
    target_dir: Path
    models: list[str]
    fixtures: list[str]
    stages: list[str]
    store: RunStore
    seed: int = 0
    repeat: int = 1
    repo_root: Path = Path(".")


class Runner:
    def __init__(self, config: RunConfig, bridge: BridgeClient, log: Log = print) -> None:
        self.c = config
        self.bridge = bridge
        self.log = log
        self._done = config.store.done_keys()

    # ------------------------------------------------------------------
    def run(self) -> str:
        t = self.c.target
        keys = {name: self._key(name) for name in self.c.fixtures}
        if self.c.store.manifest_path.exists():
            stored = int(self.c.store.read_manifest().get("repeat") or 1)
            if self.c.repeat != stored:
                raise RepeatMismatch(
                    f"stored run used --repeat {stored}; resume with --repeat {stored} or omit --repeat"
                )
            self._refuse_incompatible_resume()
        if not self.c.store.manifest_path.exists():
            self.c.store.write_manifest(
                {
                    "started_at": _now(),
                    "target": {"name": t.name, "version": t.version, "pin": t.pin.model_dump() if t.pin else None},
                    "models": self.c.models,
                    "models_meta": {},
                    "stages": self.c.stages,
                    "fixtures": {
                        name: {"version": key.version, "hash": fixture_hash(self._fixture_dir(name))}
                        for name, key in keys.items()
                    },
                    "budget_usd": t.budget_usd,
                    "thresholds": t.thresholds,
                    "seed": self.c.seed,
                    "repeat": self.c.repeat,
                    "machine": machine_info(),
                    "runtime": {"name": "ollama", "version": None},
                    "prompt_version": t.pin.commit if t.pin else None,
                }
            )
        self.bridge.setup()
        status = "complete"
        try:
            for model in self.c.models:
                for name, key in keys.items():
                    for trial in range(self.c.repeat):
                        self._run_fixture(model, name, key, trial)
        except BudgetExceeded as exc:
            status = f"stopped: {exc}"
            self.log(status)
        self.c.store.update_manifest(finished_at=_now(), status=status, spent_usd=round(self.bridge.spent_usd, 4))
        return status

    # ------------------------------------------------------------------
    def _fixture_dir(self, name: str) -> Path:
        return self.c.target_dir / "fixtures" / name

    def _key(self, name: str) -> AnswerKey:
        return load_answer_key(self._fixture_dir(name))

    def _models_env(self, model: str) -> dict[str, str]:
        return self.c.target.models_env(model)

    def _run_fixture(self, model: str, name: str, key: AnswerKey, trial: int) -> None:
        stages = self.c.stages
        if "discover" in stages or "generate" in stages:
            if key.url:
                self._discover_and_generate(model, name, key, key.url, trial)
            else:
                with FixtureServer(self._fixture_dir(name)) as srv:
                    self._discover_and_generate(model, name, key, srv.url(self.c.target.fixture_host), trial)
        if "heal" in stages and key.variants:
            self._heal(model, name, key, trial)

    def _discover_and_generate(self, model: str, name: str, key: AnswerKey, url: str, trial: int) -> None:
        env = self._models_env(model)
        disc = self._stored_detail(model, name, "discover", "flows", trial)
        if disc is None:
            self.log(f"[{model}] {name}: discover {url} trial {trial}")
            try:
                resp, usage = self._call(
                    {"op": "discover", "url": url, "models": env, "max_pages": self.c.target.max_pages}
                )
            except BridgeError as exc:
                self._row(model, name, "discover", "flows", "error", {"error": str(exc)}, _usage(exc), trial)
                return
            disc = {"flows": resp.get("flows", []), "discovery": resp.get("discovery", resp)}
            self._row(model, name, "discover", "flows", "ok", disc, usage, trial)

        if "generate" not in self.c.stages:
            return
        header = self._stored_detail(model, name, "generate", "specs", trial)
        if header is None:
            self.log(f"[{model}] {name}: generate trial {trial}")
            try:
                gen, usage = self._call({"op": "generate", "discovery": disc.get("discovery"), "models": env})
            except BridgeError as exc:
                self._row(model, name, "generate", "specs", "error", {"error": str(exc)}, _usage(exc), trial)
                return
            specs = list(gen.get("specs") or [])
            # The header keeps the payloads and the fixture URL so a later resume can finish specs.
            self._row(
                model,
                name,
                "generate",
                "specs",
                "ok",
                {"count": len(specs), "specs": specs, "fixture_url": url},
                usage,
                trial,
            )
        else:
            stored_specs = header.get("specs")
            if isinstance(stored_specs, list):
                specs = stored_specs
            else:
                expected = int(header.get("count") or 0)
                missing = [
                    i for i in range(expected) if not self._is_done(model, name, "generate", f"spec-{i:03d}", trial)
                ]
                if missing:
                    raise CollectionMismatch(
                        f"{name} trial {trial}: generation header has no stored specs, "
                        f"so spec-{missing[0]:03d} cannot be resumed. Start a new run."
                    )
                specs = []
        stored_url = str(header.get("fixture_url") or "") if header is not None else ""
        for i, spec in enumerate(specs):
            if stored_url and stored_url != url and isinstance(spec, dict):
                spec = _retarget_spec(spec, stored_url, url)
            case = f"spec-{i:03d}"
            if self._is_done(model, name, "generate", case, trial):
                continue
            problems = spec_problems(spec)
            if problems:
                self._row(
                    model, name, "generate", case, "invalid", {"spec": spec, "problems": problems}, Usage(), trial
                )
                continue
            try:
                res, usage = self._call({"op": "execute", "spec": spec, "models": env})
                outcome = "passed" if res.get("status") == "passed" else "failed"
                detail = {"spec": spec, "error": res.get("error")}
            except BridgeError as exc:
                outcome, detail, usage = "error", {"spec": spec, "error": str(exc)}, _usage(exc)
            self._row(model, name, "generate", case, outcome, detail, usage, trial)

    def _heal(self, model: str, name: str, key: AnswerKey, trial: int) -> None:
        env = self._models_env(model)
        for variant in key.variants:
            pending = [
                spec_id
                for spec_id in variant.affects
                if not self._is_done(model, name, "heal", f"{variant.id}/{spec_id}", trial)
            ]
            if not pending:
                continue
            with FixtureServer(self._fixture_dir(name), variant=variant.id) as srv:
                base = srv.url(self.c.target.fixture_host)
                for spec_id in pending:
                    spec = key.spec(spec_id).render(base)
                    self.log(f"[{model}] {name}: heal {variant.id}/{spec_id} ({variant.kind}) trial {trial}")
                    case = f"{variant.id}/{spec_id}"
                    try:
                        res, usage = self._call(
                            {"op": "heal", "spec": spec, "models": env, "max_attempts": self.c.target.max_heal_attempts}
                        )
                        final = res.get("final_status", "failed")
                        detail = {
                            "kind": variant.kind,
                            "variant": variant.id,
                            "spec_id": spec_id,
                            "initial_status": res.get("initial_status"),
                            "attempts": res.get("attempts", []),
                            "healed_spec": res.get("healed_spec"),
                            "error": res.get("error"),
                        }
                    except BridgeError as exc:
                        final, usage = "error", _usage(exc)
                        detail = {"kind": variant.kind, "variant": variant.id, "spec_id": spec_id, "error": str(exc)}
                    self._row(model, name, "heal", case, final, detail, usage, trial)

    # ------------------------------------------------------------------
    def _call(self, request: dict[str, Any]) -> tuple[dict[str, Any], Usage]:
        if self.bridge.spent_usd >= self.c.target.budget_usd:
            raise BudgetExceeded(f"budget ${self.c.target.budget_usd:.2f} reached")
        return self.bridge.call(request)

    def _refuse_incompatible_resume(self) -> None:
        """A resume may finish missing trials. It may not mix them with a different collection."""
        manifest = self.c.store.read_manifest()
        raw_target = manifest.get("target")
        stored_target = raw_target if isinstance(raw_target, dict) else {}
        raw_pin = stored_target.get("pin")
        pin = raw_pin if isinstance(raw_pin, dict) else {}
        stored_pin = pin.get("commit") or None
        current_pin = self.c.target.pin.commit if self.c.target.pin else None
        if stored_pin != current_pin:
            stored_label = str(stored_pin)[:7] if stored_pin else "no pin"
            current_label = current_pin[:7] if current_pin else "no pin"
            raise CollectionMismatch(
                f"stored run pin is {stored_label}; this target is {current_label}. Start a new run."
            )
        stored_seed = int(manifest.get("seed") or 0)
        if stored_seed != self.c.seed:
            raise CollectionMismatch(
                f"stored run used --seed {stored_seed}; resume with --seed {stored_seed} or start a new run."
            )
        raw_fixtures = manifest.get("fixtures")
        fixtures = raw_fixtures if isinstance(raw_fixtures, dict) else {}
        for name in self.c.fixtures:
            info = fixtures.get(name)
            if not isinstance(info, dict):
                continue
            stored_hash = info.get("hash")
            current_hash = fixture_hash(self._fixture_dir(name))
            if stored_hash and stored_hash != current_hash:
                raise CollectionMismatch(f"fixture {name} changed since the run. Start a new run.")

    def _stored_detail(self, model: str, fixture: str, stage: str, case: str, trial: int) -> dict[str, Any] | None:
        if not self._is_done(model, fixture, stage, case, trial):
            return None
        for row in self.c.store.rows():
            key = (row["model"], row["fixture"], row["stage"], row["case"], int(row.get("trial") or 0))
            if key == (model, fixture, stage, case, trial) and row["outcome"] != "error":
                detail: dict[str, Any] = row["detail"]
                return detail
        return None

    def _is_done(self, model: str, fixture: str, stage: str, case: str, trial: int) -> bool:
        return (model, fixture, stage, case, trial) in self._done

    def _row(
        self,
        model: str,
        fixture: str,
        stage: str,
        case: str,
        outcome: str,
        detail: dict[str, Any],
        usage: Usage,
        trial: int = 0,
    ) -> None:
        self.c.store.append(
            {
                "model": model,
                "fixture": fixture,
                "stage": stage,
                "case": case,
                "outcome": outcome,
                "detail": detail,
                "usage": usage.as_dict(),
                "at": _now(),
                "trial": trial,
            }
        )
        self._done.add((model, fixture, stage, case, trial))


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _retarget_spec(spec: dict[str, Any], old: str, new: str) -> dict[str, Any]:
    """Point stored navigation at the fixture server for this resume.

    Only a ``goto`` target or ``start_url`` that begins with the old server is rewritten.
    Assertion text and other fields stay as the model wrote them.
    """
    out = dict(spec)
    start = out.get("start_url")
    if isinstance(start, str) and start.startswith(old):
        out["start_url"] = new + start[len(old) :]
    steps: list[Any] = []
    for step in out.get("steps") or []:
        if not isinstance(step, dict):
            steps.append(step)
            continue
        step = dict(step)
        target = step.get("target")
        if step.get("action") == "goto" and isinstance(target, str) and target.startswith(old):
            step["target"] = new + target[len(old) :]
        steps.append(step)
    out["steps"] = steps
    return out


def _usage(exc: BridgeError) -> Usage:
    """Keep the wall time a failed call already spent, so a timeout still counts toward p95."""
    return Usage(seconds=exc.seconds)
