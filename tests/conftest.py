from __future__ import annotations

import sys
from pathlib import Path

import pytest

from forge.targets import Bridge, Target, load_target

ROOT = Path(__file__).resolve().parents[1]
ARGUS = ROOT / "targets" / "argus"
SHOP = ARGUS / "fixtures" / "shop-lite"


@pytest.fixture
def fake_target() -> Target:
    """The Argus target, but wired to the fake bridge and a local fixture host."""
    t = load_target(ARGUS / "target.yaml")
    return t.model_copy(
        update={
            "bridge": Bridge(command=[sys.executable, str(ROOT / "tests/fakes/fake_bridge.py")], timeout_s=30),
            "fixture_host": "127.0.0.1",
            "fixtures": ["shop-lite"],
        }
    )
