"""The Argus bridge's heal loop must survive Argus crashing on a small model's malformed diagnosis.

Live run 2026-11-30: qwen2.5:3b returned failure_type 2, and Argus raised ValueError inside SelfHealerAgent.heal.
That should score as a failed heal attempt (the test stays broken), not as a lost case.
"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
import types
from typing import Any

import pytest

from tests.conftest import ROOT


class _Result:
    def __init__(self, status: str, error: str | None = None) -> None:
        self.status = status
        self.error_message = error


class _Spec:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> _Spec:
        return cls(data)

    def to_dict(self) -> dict[str, Any]:
        return self.data


class _CrashingHealer:
    def __init__(self, pattern_store: Any = None) -> None:
        self.ai = object()

    async def heal(self, spec: Any, result: Any) -> Any:
        raise ValueError("2 is not a valid FailureType")


class _FailingTester:
    def __init__(self) -> None:
        self.ai = object()

    async def run_test(self, spec: Any) -> _Result:
        return _Result("failed", "selector #old not found")


@pytest.fixture
def bridge(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    fakes = {
        "src": types.ModuleType("src"),
        "src.agents": types.ModuleType("src.agents"),
        "src.agents.self_healer": types.SimpleNamespace(SelfHealerAgent=_CrashingHealer),
        "src.agents.ui_tester": types.SimpleNamespace(UITesterAgent=_FailingTester),
        "src.healing": types.ModuleType("src.healing"),
        "src.healing.pattern_store": types.SimpleNamespace(PatternStore=lambda: None),
        "src.storage": types.ModuleType("src.storage"),
        "src.storage.models": types.SimpleNamespace(TestSpec=_Spec),
    }
    for name, mod in fakes.items():
        monkeypatch.setitem(sys.modules, name, mod)
    spec = importlib.util.spec_from_file_location("forge_argus_bridge", ROOT / "targets/argus/bridge.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_healer_crash_is_a_failed_attempt_not_an_error(bridge: types.ModuleType) -> None:
    resp = asyncio.run(bridge._heal({"spec": {"id": "s"}, "max_attempts": 3}, bridge._UsageMeter()))
    assert resp["initial_status"] == "failed"
    assert resp["final_status"] == "failed"
    assert "error" not in resp
    assert resp["attempts"] == [
        {"fix": None, "status": "healer_error", "error": "ValueError: 2 is not a valid FailureType"}
    ]
