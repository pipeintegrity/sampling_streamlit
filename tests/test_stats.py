"""Checks against worked examples, published values and independent calculations."""
import math

import numpy as np
import pytest
from scipy import stats

import guides
import sampling_stats as ss


# --- Worked examples ---
def test_example_confidence_interval():
    low, high = ss.mean_interval(40, 3.5, 10)
    assert (round(low, 1), round(high, 1)) == (37.5, 42.5)


@pytest.mark.parametrize("pooled", [True, False])
def test_example_two_sample_t(pooled):
    r = ss.compare_means(40, 5, 10, 44, 5, 10, pooled=pooled)
    assert r.t == pytest.approx(-1.79, abs=0.005)
    assert r.df == pytest.approx(18)
    assert r.crit == pytest.approx(2.10, abs=0.005)
    assert r.p > 0.05


def test_example_sample_size():
    assert ss.n_mean_normal(6, 3, groups=1) == 32
    assert ss.n_mean_normal(6, 3, groups=2) == 63


def test_example_large_effect_needs_26_per_group():
    assert ss.n_mean_t(1, 0.8, groups=2) == 26
    assert ss.power_t(25, 0.8, groups=2) < 0.8


@pytest.mark.parametrize("rate,n", [(0.05, 59), (0.03, 99), (0.10, 29), (0.15, 19)])
def test_example_zero_failure(rate, n):
    assert ss.n_acceptance(rate) == n


def test_example_sequential_bayes():
    post = [ss.sequential_posterior(0.1, 0.6, 0.4, k) for k in range(1, 14)]
    assert post[0] == pytest.approx(0.143, abs=0.0005)
    assert post[1] == pytest.approx(0.200, abs=0.0005)
    assert post[11] < 0.95 <= post[12]
    assert ss.passes_needed(0.1, 0.6, 0.4) == 13


def test_example_beta_update():
    assert ss.beta_prob_above(0.05, 0.5, 0.5, 0, 10) == pytest.approx(0.31, abs=0.005)
    assert ss.clean_samples_needed(0.05, 0.5, 0.5) == 38
    assert ss.clean_samples_needed(0.05, 0.5, 0.5, 0, 10) == 28


# --- Published values ---
@pytest.mark.parametrize("n,coverage,conf", [(2, 0.90, 0.95), (10, 0.95, 0.95), (20, 0.95, 0.95), (50, 0.99, 0.95)])
def test_tolerance_factor_by_simulation(n, coverage, conf):
    # Draw many sample means and SDs, then count how often the limits hold the stated share.
    rng = np.random.default_rng(1)
    k = ss.tolerance_k(n, coverage, conf)
    mean = rng.normal(size=400_000) / math.sqrt(n)
    sd = np.sqrt(rng.chisquare(n - 1, size=400_000) / (n - 1))
    share = stats.norm.cdf(mean + k * sd) - stats.norm.cdf(mean - k * sd)
    assert np.mean(share >= coverage) == pytest.approx(conf, abs=0.0015)


def test_tolerance_factor_near_howe():
    # NIST e-Handbook 7.2.6.3 lists Howe's approximation, which runs slightly low at small n.
    assert ss.tolerance_k(43, 0.90, 0.99) == pytest.approx(2.217, abs=0.02)


@pytest.mark.parametrize("effect,groups,n", [(0.2, 2, 394), (0.5, 2, 64), (0.5, 1, 34)])
def test_cohen_t_test_sizes(effect, groups, n):
    assert ss.n_mean_t(1, effect, groups=groups) == n


def test_classic_survey_size():
    assert ss.n_prop_margin(0.5, 0.03) == 1068
    assert ss.n_prop_margin(0.5, 0.05) == 385
    assert ss.n_prop_margin(0.5, 0.05, population=1000) == 278


def test_exact_interval_against_scipy():
    for x, n in [(0, 10), (3, 20), (20, 20)]:
        want = stats.binomtest(x, n).proportion_ci(0.95, method="exact")
        assert ss.exact_prop_interval(x, n) == pytest.approx((want.low, want.high))
        want = stats.binomtest(x, n).proportion_ci(0.95, method="wilson")
        assert ss.wilson_interval(x, n) == pytest.approx((want.low, want.high))


def test_newcombe_published_example():
    # Newcombe (1998), 56/70 versus 48/80, method 10.
    _, low, high = ss.compare_props(56, 70, 48, 80)
    assert (low, high) == pytest.approx((0.0524, 0.3339), abs=0.0001)


# --- Agreement with SciPy and internal consistency ---
def test_compare_means_against_scipy():
    a, b = [41.2, 39.8, 44.1, 40.3, 38.9], [45.0, 47.2, 43.9, 49.1, 44.4, 46.0]
    for pooled in (True, False):
        r = ss.compare_means(np.mean(a), np.std(a, ddof=1), 5, np.mean(b), np.std(b, ddof=1), 6, pooled=pooled)
        want = stats.ttest_ind(a, b, equal_var=pooled)
        ci = want.confidence_interval()
        assert (r.t, r.p, r.low, r.high) == pytest.approx((want.statistic, want.pvalue, ci.low, ci.high))


def test_detectable_difference_matches_power():
    r = ss.compare_means(0, 1, 26, 0, 1, 26, pooled=True)
    d = ss.detectable_difference(r.se, r.df)
    assert ss.power_t(26, d, groups=2) == pytest.approx(0.8, abs=1e-6)


def test_one_sided_bounds_match_one_tailed_test():
    low, high = ss.mean_interval(40, 3.5, 10, side="upper")
    assert low == -math.inf
    t = (40 - high) / (3.5 / math.sqrt(10))
    assert stats.t.cdf(t, 9) == pytest.approx(0.05)


def test_margin_sample_size_is_smallest():
    n = ss.n_mean_margin(6, 2)
    half = lambda k: stats.t.ppf(0.975, k - 1) * 6 / math.sqrt(k)
    assert half(n) <= 2 < half(n - 1)
    assert ss.n_mean_margin(6, 2, population=20) <= 20


def test_small_population_needs_fewer_samples():
    n = ss.n_acceptance(0.05, population=100)
    assert n < 59
    # 6 of 100 is the smallest count that breaks a 5% limit.
    assert stats.hypergeom.pmf(0, 100, 6, n) <= 0.05 < stats.hypergeom.pmf(0, 100, 6, n - 1)


def test_failed_test_lowers_belief():
    assert ss.sequential_posterior(0.5, 0.6, 0.4, 1, 1) == pytest.approx(0.5)
    assert ss.passes_needed(0.1, 0.4, 0.6) is None


@pytest.mark.parametrize("text,values,bad", [
    ("1 2\n3\t4;5, 6", [1, 2, 3, 4, 5, 6], []),
    ("40.1,41.2,39", [40.1, 41.2, 39], []),
    ("42,100", [], ["42,100"]),
    ("40 n/a 41 nan", [40, 41], ["n/a", "nan"]),
    ("", [], []),
])
def test_parse_values(text, values, bad):
    got, rejected = ss.parse_values(text)
    assert list(got) == values and rejected == bad


def test_outliers():
    assert list(ss.outliers([40, 41, 42, 40.5, 41.5, 90])) == [90]
    assert len(ss.outliers([40, 41, 42, 40.5, 41.5])) == 0


@pytest.mark.parametrize("alternative", ["two-sided", "less", "greater"])
def test_mean_alternatives_against_scipy(alternative):
    a, b = [41.2, 39.8, 44.1, 40.3, 38.9], [45.0, 47.2, 43.9, 49.1, 44.4, 46.0]
    r = ss.compare_means(np.mean(a), np.std(a, ddof=1), 5, np.mean(b), np.std(b, ddof=1), 6, alternative=alternative)
    want = stats.ttest_ind(a, b, equal_var=False, alternative=alternative)
    ci = want.confidence_interval()
    assert (r.p, r.low, r.high) == pytest.approx((want.pvalue, ci.low, ci.high))


def test_f_test_interval_agrees_with_p_value():
    # Put the interval's edge exactly at a ratio of 1. The p-value must then equal alpha.
    ratio = math.sqrt(stats.f.ppf(0.975, 9, 14))
    f, p, low, high = ss.f_test(ratio, 10, 1, 15)
    assert (p, low) == pytest.approx((0.05, 1.0))
    # Swapping the samples inverts the ratio and leaves the p-value alone.
    _, p2, low2, high2 = ss.f_test(1, 15, ratio, 10)
    assert (p2, low2, high2) == pytest.approx((p, 1 / high, 1 / low))


def test_binomial_p_value():
    for side in ("less", "greater"):
        assert ss.binomial_p_value(3, 40, 0.05, side) == pytest.approx(stats.binomtest(3, 40, 0.05, side).pvalue)
    # The two-sided value reaches alpha where the exact interval's limit sits.
    low, _ = ss.exact_prop_interval(8, 40)
    assert ss.binomial_p_value(8, 40, low) == pytest.approx(0.05)


def test_one_sided_detectable_difference():
    d = ss.detectable_difference(math.sqrt(1 / 25), 24, two_sided=False)
    assert ss.power_t(25, d, two_sided=False) == pytest.approx(0.8, abs=1e-6)


def test_stopping_early_table():
    """The error rates quoted in the acceptance sampling card, calculated exactly."""
    plans = {ss.n_acceptance(0.05, allowed=c): c for c in range(20)}
    running, passed, seen = {0: 1.0}, 0.0, {}
    for n in range(1, 501):
        after = {}
        for found, chance in running.items():
            after[found] = after.get(found, 0) + chance * 0.95
            after[found + 1] = after.get(found + 1, 0) + chance * 0.05
        if n in plans:
            passed += sum(after.pop(found) for found in list(after) if found <= plans[n])
        running, seen[n] = after, passed
    for n, quoted in [(59, "4.8%"), (100, "7.5%"), (200, "11.7%"), (500, "18.3%")]:
        assert f"{seen[n]:.1%}" == quoted
        assert quoted in guides.STOPPING_EARLY
    assert f"{0.95 ** 20:.0%}" == "36%"
