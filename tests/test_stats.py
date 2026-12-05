"""Statistics and timing helpers used in the benchmark report."""
import math

import pytest

from mm.agents import AdaptiveMarketMaker
from mm.market import REGIMES, Market
from mm.stats import bootstrap_ci, mean_ci, paired_compare, percentiles, sign_test_p


def test_mean_ci_matches_formula():
    xs = [1.0, 2.0, 3.0, 4.0, 5.0]
    mean, half = mean_ci(xs)
    sd = math.sqrt(sum((x - 3) ** 2 for x in xs) / 4)
    assert mean == 3.0
    assert half == pytest.approx(1.96 * sd / math.sqrt(5))


def test_bootstrap_interval_contains_mean_and_is_repeatable():
    xs = [3.0, 7.0, 1.0, 9.0, 4.0, 6.0, 5.0, 2.0]
    lo, hi = bootstrap_ci(xs)
    assert lo < sum(xs) / len(xs) < hi
    assert bootstrap_ci(xs) == (lo, hi)          # same seed, same answer


def test_sign_test_known_values():
    assert sign_test_p(10, 0) == pytest.approx(2 / 1024)    # 10 of 10 wins
    assert sign_test_p(5, 5) == 1.0                         # an even split is no evidence
    assert sign_test_p(0, 0) == 1.0
    assert sign_test_p(8, 2) == sign_test_p(2, 8)           # two-sided, symmetric


def test_paired_compare_direction():
    better = paired_compare([10, 12, 11, 13], [5, 6, 7, 8])
    assert better["mean_diff"] == 5.0 and better["wins"] == 4 and better["ci_low"] > 0
    # for drawdown, lower is better: A having smaller values counts as a win
    dd = paired_compare([1, 2, 3], [5, 5, 5], higher_is_better=False)
    assert dd["wins"] == 3 and dd["losses"] == 0
    with pytest.raises(ValueError):
        paired_compare([1, 2], [1])


def test_percentiles_in_microseconds():
    p = percentiles([1000] * 99 + [100_000])     # ns
    assert p["p50"] == 1.0 and p["max"] == 100.0 and p["n"] == 100


def test_every_decision_and_step_is_timed():
    m = Market(REGIMES["calm"], 1, 300, [AdaptiveMarketMaker()]).run()
    assert len(m.step_ns) == 300
    assert len(m.slots["adaptive"].decide_ns) == 300
    assert all(t > 0 for t in m.step_ns)
