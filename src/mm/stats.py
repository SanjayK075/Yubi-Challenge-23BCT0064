"""Small statistics helpers (numpy only, deterministic).

mean_ci         mean with a 95% confidence interval (normal approximation)
paired_compare  compare two agents run on the SAME seeds: mean difference with a
                bootstrap 95% interval, win count, and an exact two-sided sign-test p-value
percentiles     p50 / p99 / max of a list of timings
"""
from __future__ import annotations

import math

import numpy as np

Z95 = 1.96


def mean_ci(values) -> tuple[float, float]:
    """Return (mean, half-width) so the 95% interval is mean +/- half-width."""
    x = np.asarray(values, dtype=float)
    if len(x) < 2:
        return float(x.mean()) if len(x) else 0.0, 0.0
    return float(x.mean()), float(Z95 * x.std(ddof=1) / math.sqrt(len(x)))


def bootstrap_ci(values, resamples: int = 5000, seed: int = 0) -> tuple[float, float]:
    """Percentile bootstrap 95% interval for the mean. Seeded, so results are repeatable."""
    x = np.asarray(values, dtype=float)
    if len(x) == 0:
        return 0.0, 0.0
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, len(x), size=(resamples, len(x)))].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def sign_test_p(wins: int, losses: int) -> float:
    """Exact two-sided sign test: chance of a split at least this uneven if both
    agents were equally good (each market a fair coin flip). Ties are ignored."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def paired_compare(a, b, higher_is_better: bool = True) -> dict:
    """Compare agent A against agent B, one value per shared seed."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if a.shape != b.shape:
        raise ValueError("paired samples must have the same length")
    diff = a - b
    lo, hi = bootstrap_ci(diff)
    better = diff > 0 if higher_is_better else diff < 0
    worse = diff < 0 if higher_is_better else diff > 0
    wins, losses = int(better.sum()), int(worse.sum())
    return dict(n=len(diff), mean_diff=float(diff.mean()), ci_low=lo, ci_high=hi,
                wins=wins, losses=losses, p_value=sign_test_p(wins, losses))


def percentiles(ns_values) -> dict:
    """Timings in nanoseconds -> p50 / p99 / max in microseconds."""
    x = np.asarray(ns_values, dtype=float) / 1000.0
    if len(x) == 0:
        return dict(p50=0.0, p99=0.0, max=0.0, n=0)
    return dict(p50=float(np.percentile(x, 50)), p99=float(np.percentile(x, 99)),
                max=float(x.max()), n=int(len(x)))
