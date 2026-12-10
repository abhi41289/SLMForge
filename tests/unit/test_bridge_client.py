import sys

import pytest

from forge.bridge import BridgeClient, BridgeError
from forge.targets import Bridge
from tests.conftest import ROOT


def _client(code: str) -> BridgeClient:
    return BridgeClient(Bridge(command=[sys.executable, "-c", code], timeout_s=5), cwd=ROOT)


def test_reads_last_json_line_and_usage() -> None:
    c = _client('print("log"); print(\'{"ok": 1, "usage": {"cost_usd": 0.5}}\')')
    data, usage = c.call({"op": "discover"})
    assert data["ok"] == 1 and usage.cost_usd == 0.5 and c.spent_usd == 0.5


def test_nonzero_exit_is_an_error() -> None:
    with pytest.raises(BridgeError, match="exited 3"):
        _client("import sys; sys.exit(3)").call({"op": "discover"})


def test_no_json_is_an_error() -> None:
    with pytest.raises(BridgeError, match="no JSON"):
        _client('print("hello")').call({"op": "discover"})


def test_error_field_raises_except_for_execute() -> None:
    code = 'print(\'{"error": "boom", "status": "failed"}\')'
    with pytest.raises(BridgeError, match="boom"):
        _client(code).call({"op": "heal"})
    data, _ = _client(code).call({"op": "execute"})
    assert data["status"] == "failed"


def test_failed_call_spend_still_counts_toward_the_budget() -> None:
    c = _client('print(\'{"error": "boom", "usage": {"cost_usd": 0.25}}\')')
    with pytest.raises(BridgeError, match="boom"):
        c.call({"op": "generate"})
    assert c.spent_usd == 0.25


def test_timeout_is_an_error() -> None:
    c = BridgeClient(Bridge(command=[sys.executable, "-c", "import time; time.sleep(3)"], timeout_s=1), cwd=ROOT)
    with pytest.raises(BridgeError, match="timed out") as caught:
        c.call({"op": "discover"})
    assert caught.value.seconds >= 1
