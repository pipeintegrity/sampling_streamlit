"""Statistical calculations used by the app. No Streamlit code lives here, so it can be tested directly."""
import math
import re
from dataclasses import dataclass

import numpy as np
from scipy import integrate, optimize, stats

MAX_N = 10_000_000


# --- Reading data -----------------------------------------------------------
def parse_values(text):
    """Return (numbers, rejected tokens) from pasted text, a spreadsheet column or a list."""
    numbers, rejected = [], []
    # A comma inside digits such as 42,100 is ambiguous, so it is reported instead of being split.
    for token in re.split(r"[\s;]+|,(?!\d{3}(?!\d))|(?<!\d),", text or ""):
        if not token:
            continue
        try:
            value = float(token)
        except ValueError:
            rejected.append(token)
            continue
        if math.isfinite(value):
            numbers.append(value)
        else:
            rejected.append(token)
    return np.array(numbers), rejected


def outliers(values):
    """Values more than 3.5 robust standard deviations from the median (Iglewicz and Hoaglin)."""
    values = np.asarray(values, dtype=float)
    if len(values) < 5:
        return np.array([])
    centre = np.median(values)
    mad = np.median(np.abs(values - centre))
    if mad == 0:
        return np.array([])
    return values[0.6745 * np.abs(values - centre) / mad > 3.5]


# --- Sample size ------------------------------------------------------------
def _smallest_n(meets, start=2):
    """Smallest n for which meets(n) is true, given that it stays true for larger n."""
    if meets(start):
        return start
    low, high = start, start * 2
    while not meets(high):
        low, high = high, high * 2
        if high > MAX_N:
            raise ValueError("The required sample is over 10 million. Use a larger difference or margin.")
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (low, mid) if meets(mid) else (mid, high)
    return high


def _z_sum(alpha, power, two_sided):
    return stats.norm.ppf(1 - alpha / (2 if two_sided else 1)) + stats.norm.ppf(power)


def n_mean_normal(sd, diff, alpha=0.05, power=0.8, two_sided=True, groups=1):
    """Normal formula: Equation 6 of the paper for one sample, Equation 5 (per group) for two."""
    return max(math.ceil(groups * (_z_sum(alpha, power, two_sided) * sd / diff) ** 2 - 1e-9), 1)


def power_t(n, effect, alpha=0.05, two_sided=True, groups=1):
    """Power of a one-sample or equal-n two-sample t-test. effect is difference / SD."""
    df = groups * (n - 1)
    shift = abs(effect) * math.sqrt(n / groups)
    crit = stats.t.ppf(1 - alpha / (2 if two_sided else 1), df)
    # For large df the noncentral t can return nan; the normal limit is exact enough there.
    if df > 5000:
        return float(stats.norm.sf(crit - shift) + (stats.norm.cdf(-crit - shift) if two_sided else 0))
    upper = stats.nct.sf(crit, df, shift)
    lower = stats.nct.cdf(-crit, df, shift) if two_sided else 0.0
    return float(upper + (0.0 if np.isnan(lower) else lower))


def n_mean_t(sd, diff, alpha=0.05, power=0.8, two_sided=True, groups=1):
    """Sample size (per group) for a t-test, where the SD will be estimated from the sample."""
    return _smallest_n(lambda n: power_t(n, diff / sd, alpha, two_sided, groups) >= power)


def n_mean_margin(sd, margin, conf=0.95, population=None, sd_known=False):
    """Samples needed so the confidence interval for a mean is no wider than +/- margin."""
    def meets(n):
        if population and n >= population:
            return True
        crit = stats.norm.ppf((1 + conf) / 2) if sd_known else stats.t.ppf((1 + conf) / 2, n - 1)
        fpc = math.sqrt((population - n) / (population - 1)) if population else 1
        return crit * sd / math.sqrt(n) * fpc <= margin * (1 + 1e-12)
    needed = _smallest_n(meets)
    return min(needed, population) if population else needed


def n_prop_margin(p, margin, conf=0.95, population=None):
    """Samples needed to estimate a percentage to within +/- margin (normal approximation)."""
    n0 = stats.norm.ppf((1 + conf) / 2) ** 2 * p * (1 - p) / margin ** 2
    if population:
        n0 = n0 / (1 + (n0 - 1) / population)
    return max(math.ceil(n0 - 1e-9), 1)


def n_prop_test(p0, p1, alpha=0.05, power=0.8, two_sided=True, groups=1):
    """Samples (per group) to tell p1 from a reference p0, or from a second group at p0."""
    za = stats.norm.ppf(1 - alpha / (2 if two_sided else 1))
    zb = stats.norm.ppf(power)
    if groups == 1:
        top = za * math.sqrt(p0 * (1 - p0)) + zb * math.sqrt(p1 * (1 - p1))
    else:
        mean = (p0 + p1) / 2
        top = za * math.sqrt(2 * mean * (1 - mean)) + zb * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))
    return max(math.ceil((top / (p1 - p0)) ** 2 - 1e-9), 1)


# --- Intervals --------------------------------------------------------------
def mean_interval(mean, sd, n, conf=0.95, side="two-sided"):
    """t interval for a mean. side is 'two-sided', 'upper' (upper bound only) or 'lower'."""
    se = sd / math.sqrt(n)
    crit = stats.t.ppf((1 + conf) / 2 if side == "two-sided" else conf, n - 1)
    low = -math.inf if side == "upper" else mean - crit * se
    high = math.inf if side == "lower" else mean + crit * se
    return float(low), float(high)


def exact_prop_interval(x, n, conf=0.95, side="two-sided"):
    """Clopper-Pearson interval, which never covers less than the stated confidence."""
    a = (1 - conf) / 2 if side == "two-sided" else 1 - conf
    low = 0.0 if x == 0 or side == "upper" else stats.beta.ppf(a, x, n - x + 1)
    high = 1.0 if x == n or side == "lower" else stats.beta.ppf(1 - a, x + 1, n - x)
    return float(low), float(high)


def wilson_interval(x, n, conf=0.95):
    z = stats.norm.ppf((1 + conf) / 2)
    p = x / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z / (1 + z * z / n) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return float(max(0.0, centre - half)), float(min(1.0, centre + half))


def tolerance_k(n, coverage, conf):
    """Exact two-sided normal tolerance factor k, for limits of mean +/- k * SD."""
    df = n - 1

    def confidence(k):
        def integrand(z):
            r2 = stats.ncx2.ppf(coverage, 1, z * z / n) if z > 0 else stats.chi2.ppf(coverage, 1)
            return 2 * stats.norm.pdf(z) * stats.chi2.sf(df * r2 / k ** 2, df)
        return integrate.quad(integrand, 0, 8, limit=100)[0]

    # Howe's approximation is close to the answer, so search around it.
    guess = stats.norm.ppf((1 + coverage) / 2) * math.sqrt(df * (1 + 1 / n) / stats.chi2.ppf(1 - conf, df))
    return float(optimize.brentq(lambda k: confidence(k) - conf, guess * 0.3, guess * 3, xtol=1e-6))


# --- Comparing two samples --------------------------------------------------
@dataclass
class MeanComparison:
    diff: float
    low: float
    high: float
    t: float
    df: float
    crit: float
    p: float
    se: float


def compare_means(m1, s1, n1, m2, s2, n2, alpha=0.05, pooled=False):
    """Two-sided t-test of sample 1 minus sample 2: Welch, or pooled as in the paper's Equation 4."""
    if pooled:
        df = n1 + n2 - 2
        var = ((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / df
        se = math.sqrt(var * (1 / n1 + 1 / n2))
    else:
        v1, v2 = s1 ** 2 / n1, s2 ** 2 / n2
        se = math.sqrt(v1 + v2)
        df = (v1 + v2) ** 2 / (v1 ** 2 / (n1 - 1) + v2 ** 2 / (n2 - 1))
    if se == 0:
        raise ValueError("Both samples have no variation, so they can't be compared with a t-test.")
    diff = m1 - m2
    t = diff / se
    crit = float(stats.t.ppf(1 - alpha / 2, df))
    return MeanComparison(diff, diff - crit * se, diff + crit * se, t, float(df), crit,
                          float(2 * stats.t.sf(abs(t), df)), se)


def detectable_difference(se, df, alpha=0.05, power=0.8):
    """True difference that a two-sided t-test with this standard error and df would detect."""
    crit = stats.t.ppf(1 - alpha / 2, df)
    shift = optimize.brentq(
        lambda d: stats.nct.sf(crit, df, d) + np.nan_to_num(stats.nct.cdf(-crit, df, d)) - power,
        0.01, crit + 40)
    return float(shift * se)


def compare_spread_summary(s1, n1, s2, n2):
    """Two-sided F-test for equal variances."""
    f = (s1 / s2) ** 2
    tail = min(stats.f.sf(f, n1 - 1, n2 - 1), stats.f.cdf(f, n1 - 1, n2 - 1))
    return float(min(1.0, 2 * tail))


def compare_spread_raw(a, b):
    """Brown-Forsythe test, which tolerates data that isn't normally distributed."""
    return float(stats.levene(a, b, center="median").pvalue)


def compare_shape(a, b):
    """Two-sample Kolmogorov-Smirnov test."""
    return float(stats.ks_2samp(a, b).pvalue)


def compare_props(x1, n1, x2, n2, conf=0.95):
    """Return (p-value, low, high): Fisher's exact test and Newcombe's interval for p1 - p2."""
    p = stats.fisher_exact([[x1, n1 - x1], [x2, n2 - x2]]).pvalue
    p1, p2 = x1 / n1, x2 / n2
    l1, u1 = wilson_interval(x1, n1, conf)
    l2, u2 = wilson_interval(x2, n2, conf)
    low = p1 - p2 - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    high = p1 - p2 + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return float(p), float(low), float(high)


# --- Acceptance sampling ----------------------------------------------------
def n_acceptance(max_rate, conf=0.95, allowed=0, population=None):
    """Smallest sample showing the rate is no more than max_rate if at most `allowed` are found.

    With a population size, returns None when even a full census is needed.
    """
    if population:
        bad = math.floor(population * max_rate + 1e-9) + 1
        if bad > population or bad <= allowed:
            return None
        for n in range(allowed + 1, population + 1):
            if stats.hypergeom.cdf(allowed, population, bad, n) <= 1 - conf + 1e-12:
                return n
        return None
    return _smallest_n(lambda n: stats.binom.cdf(allowed, n, max_rate) <= 1 - conf + 1e-12, allowed + 1)


# --- Bayesian updating ------------------------------------------------------
def sequential_posterior(prior, pass_if_true, pass_if_false, passes, fails=0):
    """Probability the claim is true after independent tests, starting from prior."""
    log_odds = (math.log(prior / (1 - prior))
                + passes * math.log(pass_if_true / pass_if_false)
                + fails * math.log((1 - pass_if_true) / (1 - pass_if_false)))
    return 1 / (1 + math.exp(-log_odds)) if log_odds > -700 else 0.0


def passes_needed(prior, pass_if_true, pass_if_false, target=0.95, fails=0):
    """Total passing tests needed to reach target, or None when passing tests aren't evidence."""
    if pass_if_true <= pass_if_false:
        return None
    n = 0
    while sequential_posterior(prior, pass_if_true, pass_if_false, n, fails) < target - 1e-12:
        n += 1
        if n > 100_000:
            return None
    return n


def beta_prob_above(limit, a, b, x, n):
    """Probability that the true rate is above limit, after x found in n, from a Beta(a, b) prior."""
    return float(stats.beta.sf(limit, a + x, b + n - x))


def clean_samples_needed(limit, a, b, x=0, n=0, target=0.95):
    """Further samples with nothing found until P(rate <= limit) reaches target."""
    def meets(extra):
        return beta_prob_above(limit, a, b, x, n + extra) <= 1 - target + 1e-12
    return 0 if meets(0) else _smallest_n(meets, 1)
