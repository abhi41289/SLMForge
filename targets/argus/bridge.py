"""SLM Forge bridge for Argus. Runs INSIDE the Argus container (workdir /app).

Reads one JSON request on stdin and prints one JSON response as the last stdout line.
Model tiers are set per request from `models`, before any Argus module reads settings.

Ops: discover, generate, execute, heal. See docs/design/eval-harness.md.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from typing import Any


def _set_models(models: dict[str, str]) -> None:
    for env, tag in models.items():
        os.environ[env] = tag
    # Ollama via LiteLLM: let callers point at the host's Ollama.
    os.environ.setdefault("OLLAMA_API_BASE", os.environ.get("FORGE_OLLAMA_BASE", "http://host.docker.internal:11434"))
    os.environ["SKOPAQ_COGNEE_ENABLED"] = "false"  # no cross-run memory: every case starts clean


class _UsageMeter:
    """Sums tokens and cost over every AIClient an op creates."""

    def __init__(self) -> None:
        self.clients: list[Any] = []

    def track(self, agent: Any) -> Any:
        self.clients.append(agent.ai)
        return agent

    def totals(self, seconds: float) -> dict[str, Any]:
        return {
            "input_tokens": sum(getattr(c, "total_input_tokens", 0) for c in self.clients),
            "output_tokens": sum(getattr(c, "total_output_tokens", 0) for c in self.clients),
            "cost_usd": sum(float(getattr(c, "_cumulative_cost", 0.0)) for c in self.clients),
            "seconds": round(seconds, 3),
        }


async def _discover(req: dict[str, Any], meter: _UsageMeter) -> dict[str, Any]:
    from src.agents.auto_discovery import AutoDiscoveryAgent

    agent = meter.track(AutoDiscoveryAgent())
    result = await agent.discover(req["url"], max_pages=int(req.get("max_pages", 8)))
    data = result.to_dict()
    return {"flows": data.get("flows", []), "discovery": data}


async def _generate(req: dict[str, Any], meter: _UsageMeter) -> dict[str, Any]:
    from src.agents.test_planner import TestPlannerAgent

    planner = meter.track(TestPlannerAgent())
    specs = await planner.plan(req["discovery"])
    return {"specs": [s.to_dict() for s in specs]}


async def _execute_spec(spec_data: dict[str, Any], meter: _UsageMeter) -> Any:
    from src.agents.ui_tester import UITesterAgent
    from src.storage.models import TestSpec

    tester = meter.track(UITesterAgent())
    return await tester.run_test(TestSpec.from_dict(spec_data))


async def _execute(req: dict[str, Any], meter: _UsageMeter) -> dict[str, Any]:
    result = await _execute_spec(req["spec"], meter)
    return {"status": str(result.status), "error": result.error_message}


async def _heal(req: dict[str, Any], meter: _UsageMeter) -> dict[str, Any]:
    """Run the spec; while it fails, ask Argus's healer for a fix and re-run. Mirrors Argus's loop."""
    from src.agents.self_healer import SelfHealerAgent
    from src.healing.pattern_store import PatternStore
    from src.storage.models import TestSpec

    healer = meter.track(SelfHealerAgent(pattern_store=PatternStore()))  # fresh, in-memory: no learned fixes
    spec = TestSpec.from_dict(req["spec"])
    result = await _execute_spec(spec.to_dict(), meter)
    initial = str(result.status)
    attempts: list[dict[str, Any]] = []
    for _ in range(int(req.get("max_attempts", 3))):
        if str(result.status) == "passed":
            break
        try:
            healed = await healer.heal(spec, result)
        except Exception as exc:  # Argus could not use the model's diagnosis (e.g. a non-enum failure_type)
            attempts.append({"fix": None, "status": "healer_error", "error": f"{type(exc).__name__}: {exc}"})
            break
        if healed is None:
            attempts.append({"fix": None, "status": "gave_up", "error": result.error_message})
            break
        fix = _diff(spec.to_dict(), healed.to_dict())
        spec = healed
        result = await _execute_spec(spec.to_dict(), meter)
        attempts.append({"fix": fix, "status": str(result.status), "error": result.error_message})
    final = "passed" if str(result.status) == "passed" else "failed"
    return {
        "initial_status": initial,
        "final_status": final,
        "attempts": attempts,
        "healed_spec": spec.to_dict() if attempts else None,
    }


def _diff(before: dict[str, Any], after: dict[str, Any]) -> str:
    changes = []
    for part in ("steps", "assertions"):
        for i, (a, b) in enumerate(zip(before.get(part, []), after.get(part, []), strict=False)):
            if a != b:
                changes.append(
                    f"{part}[{i}]: {json.dumps(a, ensure_ascii=False)} -> {json.dumps(b, ensure_ascii=False)}"
                )
        if len(before.get(part, [])) != len(after.get(part, [])):
            changes.append(f"{part}: {len(before.get(part, []))} -> {len(after.get(part, []))} items")
    return "; ".join(changes) or "no visible change"


OPS = {"discover": _discover, "generate": _generate, "execute": _execute, "heal": _heal}


def main() -> int:
    req = json.loads(sys.stdin.read())
    _set_models(req.get("models", {}))
    meter = _UsageMeter()
    start = time.monotonic()
    try:
        op = OPS[req["op"]]
        resp = asyncio.run(op(req, meter))
    except Exception as exc:  # report, never crash silently
        resp = {"error": f"{type(exc).__name__}: {exc}"}
        if req.get("op") == "execute":
            resp["status"] = "failed"
    resp["usage"] = meter.totals(time.monotonic() - start)
    print(json.dumps(resp, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
