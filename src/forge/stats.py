"""Tail-aware statistics: confidence intervals, pass^k and percentiles.

Means hide the failures that matter in CI. These helpers make the tail visible.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Hashable, Iterable, Sequence


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion. (0, 1) when there is no data."""
    if total <= 0:
        return (0.0, 1.0)
    return wilson_interval_p(successes / total, total, z)


def wilson_interval_p(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson interval for an observed proportion ``p`` over ``n`` independent cases.

    Used when trials are pooled into a rate but the sample size is the number of distinct
    cases (repeats are not independent). ``(0, 1)`` when ``n <= 0``.

    centre = (p + z²/2n) / (1 + z²/n);  half = z·sqrt(p(1-p)/n + z²/4n²) / (1 + z²/n)
    """
    if n <= 0:
        return (0.0, 1.0)
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(max(0.0, p * (1 - p)) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def pass_hat_k(trials: Iterable[tuple[Hashable, bool]], k: int) -> float:
    """Share of cases that succeeded in all of their first k trials (tau-bench's pass^k).

    ``trials`` is (case_id, passed) per trial. Cases with fewer than k trials are left out.
    """
    by_case: dict[Hashable, list[bool]] = defaultdict(list)
    for case_id, ok in trials:
        by_case[case_id].append(ok)
    eligible = [runs[:k] for runs in by_case.values() if len(runs) >= k]
    if not eligible:
        return 0.0
    return sum(1 for runs in eligible if all(runs)) / len(eligible)


def ever_failed(trials: Iterable[tuple[str, bool]]) -> list[str]:
    """Case ids that failed in at least one trial (for 'any false heal over k runs')."""
    return sorted({case_id for case_id, ok in trials if not ok})


def percentile(values: Sequence[float], q: float) -> float:
    """Nearest-rank percentile (q in 0..100). 0.0 for no data."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[rank - 1]


def worst(values_by_group: dict[str, float]) -> tuple[str, float]:
    """The lowest-scoring group, e.g. the worst fixture."""
    if not values_by_group:
        return ("", 0.0)
    group = min(values_by_group, key=lambda g: values_by_group[g])
    return (group, values_by_group[group])
