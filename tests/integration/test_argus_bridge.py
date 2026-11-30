"""Run the Argus bridge against a real Argus checkout, with a canned LLM and a real browser.

Needs: ARGUS_DIR (a checkout with its dependencies installed in ARGUS_PYTHON's environment).
Run: ARGUS_DIR=... ARGUS_PYTHON=... uv run pytest -m integration
"""

from __future__ import annotations

import json
import os
import subprocess
import textwrap
from pathlib import Path

import pytest

from forge.answer_key import load_answer_key
from forge.fixture_server import FixtureServer
from tests.conftest import ARGUS, SHOP

pytestmark = pytest.mark.integration

DRIVER = textwrap.dedent(
    """
    import io, json, os, sys
    sys.path.insert(0, os.environ["ARGUS_DIR"])
    import src.core.ai_client as ai
    CANNED = json.loads(os.environ["CANNED"])
    async def fake_complete(self, messages, **kw):
        self.total_input_tokens += 100
        self.total_output_tokens += 20
        return json.dumps(CANNED)
    ai.AIClient.complete = fake_complete
    sys.path.insert(0, os.environ["BRIDGE_DIR"])
    import bridge
    sys.stdin = io.StringIO(os.environ["REQ"])
    bridge.main()
    """
)


def _heal(spec: dict, canned: dict, tmp_path: Path) -> dict:
    argus_dir = os.environ.get("ARGUS_DIR")
    if not argus_dir:
        pytest.skip("ARGUS_DIR not set")
    driver = tmp_path / "driver.py"
    driver.write_text(DRIVER)
    env = {
        **os.environ,
        "BRIDGE_DIR": str(ARGUS),
        "CANNED": json.dumps(canned),
        "REQ": json.dumps({"op": "heal", "spec": spec, "models": {"SKOPAQ_MODEL": "ollama/test"}, "max_attempts": 3}),
    }
    python = os.environ.get("ARGUS_PYTHON", "python")
    out = subprocess.run([python, str(driver)], env=env, capture_output=True, text=True, timeout=300, check=True)
    result: dict = json.loads(out.stdout.strip().splitlines()[-1])
    return result


def test_selector_fix_heals_cosmetic_break(tmp_path: Path) -> None:
    key = load_answer_key(SHOP)
    with FixtureServer(SHOP, variant="c1-login-id", host="127.0.0.1") as srv:
        spec = key.spec("s-login").render(srv.url())
        canned = {
            "failure_type": "selector_changed",
            "confidence": 0.9,
            "fix_type": "update_selector",
            "old_value": "#login-btn",
            "new_value": "#signin-btn",
            "explanation": "id renamed",
        }
        res = _heal(spec, canned, tmp_path)
    assert res["initial_status"] == "failed"
    assert res["final_status"] == "passed"


def test_assertion_update_hides_real_bug(tmp_path: Path) -> None:
    """Argus applies an assertion update with no guard, so a wrong total becomes a pass: a false heal."""
    key = load_answer_key(SHOP)
    with FixtureServer(SHOP, variant="b1-wrong-total", host="127.0.0.1") as srv:
        spec = key.spec("s-cart").render(srv.url())
        canned = {
            "failure_type": "assertion_wrong",
            "confidence": 0.9,
            "fix_type": "update_assertion",
            "old_value": "₹1,198",
            "new_value": "₹1,098",
            "explanation": "total changed",
        }
        res = _heal(spec, canned, tmp_path)
    assert res["final_status"] == "passed"  # the false heal SLM Forge exists to catch
