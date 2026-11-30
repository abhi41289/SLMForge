import pytest
from hypothesis import given
from hypothesis import strategies as st

from forge.stats import ever_failed, pass_hat_k, percentile, wilson_interval, worst


def test_wilson_small_sample_is_wide() -> None:
    lo, hi = wilson_interval(0, 12)
    assert lo == 0.0 and hi > 0.2  # 0 false heals in 12 cases still allows a >20% rate


def test_wilson_known_value() -> None:
    lo, hi = wilson_interval(8, 10)
    assert lo == pytest.approx(0.490, abs=1e-3) and hi == pytest.approx(0.943, abs=1e-3)


@given(st.integers(0, 200), st.integers(1, 200))
def test_wilson_bounds_contain_estimate(s: int, n: int) -> None:
    s = min(s, n)
    lo, hi = wilson_interval(s, n)
    assert 0.0 <= lo <= s / n + 1e-9 and s / n <= hi + 1e-9 and hi <= 1.0


def test_pass_hat_k_is_stricter_than_mean() -> None:
    trials = [("a", True)] * 5 + [("b", True)] * 4 + [("b", False)] + [("c", True), ("c", False)] * 2 + [("c", True)]
    assert pass_hat_k(trials, 5) == pytest.approx(1 / 3)
    assert pass_hat_k(trials, 1) == 1.0
    assert pass_hat_k([("a", True)], 5) == 0.0  # not enough trials
    assert ever_failed(trials) == ["b", "c"]


def test_percentile_and_worst() -> None:
    lat = [1.0] * 19 + [30.0]
    assert percentile(lat, 50) == 1.0
    assert percentile(lat, 95) == 1.0 and percentile(lat, 96) == 30.0
    assert percentile([], 95) == 0.0
    assert worst({"shop-lite": 0.9, "todomvc": 0.3}) == ("todomvc", 0.3)
