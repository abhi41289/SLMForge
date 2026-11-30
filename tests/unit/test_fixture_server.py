import urllib.error
import urllib.request

import pytest

from forge.fixture_server import FixtureServer
from tests.conftest import SHOP


def _get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return str(resp.read().decode())


def test_healthy_serves_site() -> None:
    with FixtureServer(SHOP, host="127.0.0.1") as srv:
        assert "₹1,198" in _get(f"{srv.url()}/cart.html")


def test_variant_overrides_only_its_files() -> None:
    with FixtureServer(SHOP, variant="b1-wrong-total", host="127.0.0.1") as srv:
        assert "₹1,098" in _get(f"{srv.url()}/cart.html")
        assert 'id="login-btn"' in _get(f"{srv.url()}/index.html")


def test_missing_page_is_404() -> None:
    with (
        FixtureServer(SHOP, variant="b2-checkout-broken", host="127.0.0.1") as srv,
        pytest.raises(urllib.error.HTTPError),
    ):
        _get(f"{srv.url()}/checkout-v2.html")


def test_unknown_variant_raises() -> None:
    with pytest.raises(FileNotFoundError):
        FixtureServer(SHOP, variant="nope")
