"""Pages for the most common sampling tests."""
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import guides
import sampling_stats as ss
import ui

LINE = "#4F46E5"
INK = "#334155"


def fmt(x):
    return f"{x:,.4g}" if abs(x) < 1e4 else f"{x:,.0f}"


def pct(x, digits=1):
    return f"{x * 100:.{digits}f}%"


def p_text(p):
    return "< 0.001" if p < 0.001 else f"= {p:.3f}"


def page(title, caption, guide):
    st.title(title)
    st.caption(caption)
    with st.expander("Purpose and variables"):
        st.markdown(guide)
    left, right = st.columns([2, 3], gap="large")
    return left, right


def line_chart(x, y, title, xlabel, ylabel, target=None, mark=None, percent=True, step=False):
    """One curve, with an optional target line and one labelled point."""
    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="lines+markers" if len(x) <= 40 else "lines",
        line=dict(color=LINE, width=2, shape="hv" if step else "linear"), marker=dict(size=8),
        hovertemplate=f"{xlabel}: %{{x}}<br>{ylabel}: %{{y:{'.1%' if percent else '.4g'}}}<extra></extra>"))
    if target is not None:
        fig.add_hline(y=target, line_dash="dash", line_color="#64748B", line_width=1.5,
                      annotation_text=f"Target {target:.0%}", annotation_position="bottom right",
                      annotation_font_color=INK)
    if mark:
        fig.add_trace(go.Scatter(x=[mark[0]], y=[mark[1]], mode="markers+text", text=[mark[2]],
                                 textposition="top left", textfont=dict(color=INK, size=13), hoverinfo="skip",
                                 marker=dict(color=LINE, size=12, line=dict(color="white", width=2))))
    fig.update_layout(title=dict(text=title, font=dict(size=15)), height=330, showlegend=False,
                      margin=dict(l=10, r=10, t=45, b=10), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(color=INK))
    fig.update_xaxes(title=xlabel, showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(title=ylabel, gridcolor="#E2E8F0", zeroline=False)
    if percent:
        fig.update_yaxes(tickformat=".0%", range=[0, 1.12])
    ui.chart(fig)


def alpha_input():
    return ui.number_input("Significance level (α)", value=0.05, min_value=0.001, max_value=0.5, step=0.01, format="%.3f")


def conf_input():
    return ui.number_input("Confidence level (1 − α)", value=0.95, min_value=0.5, max_value=0.999, step=0.01, format="%.3f")


def measured_sample(name, key, mean, sd, n, raw_text, raw):
    """Read one sample as raw data or summary statistics. Returns (mean, sd, n, values) or None."""
    if raw:
        text = ui.text_area(f"{name} data", value=raw_text, key=f"{key}_raw", height=130,
                            help="Paste a spreadsheet column, or separate values with spaces or commas.")
        values, rejected = ss.parse_values(text)
        if rejected:
            st.error(f"{name}: these entries aren't plain numbers: {', '.join(rejected[:5])}. "
                     "Correct or remove them to see a result. Write 42,100 as 42100.")
            return None
        if len(values) < 2:
            st.info(f"{name} needs at least 2 values.")
            return None
        st.caption(f"n = {len(values)}, x̄ = {fmt(values.mean())}, s = {fmt(values.std(ddof=1))}")
        return float(values.mean()), float(values.std(ddof=1)), len(values), values
    m = ui.number_input(f"{name} mean (x̄)", value=mean, key=f"{key}_m", format="%g") if mean is not None else None
    s = ui.number_input(f"{name} standard deviation (s)", value=sd, min_value=0.0, key=f"{key}_s", format="%g")
    k = ui.number_input(f"{name} size (n)", value=n, min_value=2, step=1, key=f"{key}_n")
    return m, s, int(k), None


def count_sample(name, key, x, n):
    trials = ui.number_input(f"{name} size (n)", value=n, min_value=1, step=1, key=f"{key}_t")
    found = ui.number_input(f"{name} occurrences (x)", value=x, min_value=0, step=1, key=f"{key}_x",
                            help="Number of items with the characteristic being counted, such as nonconforming items.")
    if found > trials:
        st.error(f"{name}: occurrences can't exceed the sample size.")
        return None
    return int(found), int(trials)


def data_cautions(name, n, values):
    if n < 5:
        ui.caution(f"{name} has n = {n}. The standard deviation estimate is very imprecise at this size.")
    if values is not None:
        odd = ss.outliers(values)
        if len(odd):
            ui.caution(f"{name} has possible outliers (modified z-score above 3.5): {', '.join(fmt(v) for v in odd[:5])}. "
                       "Check for recording errors before excluding any value.")


def decision(reject, h0, h1, p, alpha, plain):
    """The single conclusion of a hypothesis test."""
    compare = f"p {p_text(p)}, {'below' if reject else 'not below'} α = {alpha:g}."
    if reject:
        ui.answer(f"Reject H₀: {h0}", f"{compare} The data support H₁: {h1}. {plain}", "danger")
    else:
        ui.answer(f"Fail to reject H₀: {h0}", f"{compare} {plain} This does not prove H₀.", "default")


def limits_text(low, high, show=fmt):
    if math.isinf(low):
        return f"≤ {show(high)}"
    if math.isinf(high):
        return f"≥ {show(low)}"
    return f"{show(low)} to {show(high)}"


# --- Sample size ------------------------------------------------------------
TWO_SAMPLE, ONE_SAMPLE, ESTIMATE = "Two-sample test", "One-sample test against a reference value", "Estimation (confidence interval width)"


def sample_size():
    left, right = page("Sample Size Determination", "Sample size for a hypothesis test at a given significance level and power, or for a "
                       "confidence interval of a given width.", guides.SAMPLE_SIZE)
    with left:
        mean = ui.radio("Parameter", ["Mean", "Proportion"]) == "Mean"
        design = ui.radio("Study design", [TWO_SAMPLE, ONE_SAMPLE, ESTIMATE])
        if design == ESTIMATE:
            conf, alpha, power, two_sided = conf_input(), None, None, True
        else:
            two_sided = ui.radio("Alternative hypothesis", ["Two-sided", "One-sided"],
                                 help="Use one-sided when only one direction is of concern, such as yield strength below a "
                                      "specified minimum. Choose before collecting data.") == "Two-sided"
            alpha = alpha_input()
            conf = 1 - alpha
            power = ui.number_input("Power (1 − β)", value=0.80, min_value=0.5, max_value=0.999, step=0.05, format="%.3f")
    try:
        (_size_mean if mean else _size_proportion)(left, right, design, conf, alpha, power, two_sided)
    except ValueError as error:
        right.error(str(error))


def _population():
    size = ui.number_input("Population size (N), 0 if large", value=0, min_value=0, step=1,
                           help="Applies the finite population correction. It matters when n exceeds about 10% of N.")
    return int(size) if size > 1 else None


def _size_mean(left, right, design, conf, alpha, power, two_sided):
    groups = 2 if design == TWO_SAMPLE else 1
    with left:
        sd = ui.number_input("Standard deviation (σ)", value=6.0, min_value=1e-9, format="%g")
        known = ui.radio("Basis for σ", ["Known (z)", "Estimated from the sample (t)"],
                         help="Known: well established from historical or industry data. Estimated: the analysis will use a t-test.") == "Known (z)"
        diff = ui.number_input("Margin of error (E)" if design == ESTIMATE else "Minimum detectable difference (δ)",
                               value=3.0, min_value=1e-9, format="%g")
        population = _population() if design == ESTIMATE else None
    if design == ESTIMATE:
        n = ss.n_mean_margin(sd, diff, conf, population, sd_known=known)
        with right:
            ui.answer(f"n = {n:,}", f"Gives a {conf * 100:g}% confidence interval for the mean of about ±{fmt(diff)} when σ = {fmt(sd)}.", "success")
            sizes = np.unique(np.linspace(2, max(n * 2, 12), 60).astype(int))
            half = [-(ss.mean_interval(0, sd, int(k), conf)[0]) for k in sizes]
            line_chart(sizes, half, "Margin of error by sample size (t, infinite population)", "Sample size (n)", "Margin of error (E)", percent=False)
            ui.notes("Smallest n for which critical value × σ / √n ≤ E, using z when σ is known and t when it is estimated.",
                     ["Random, independent observations.", f"σ is approximately {fmt(sd)}."])
        return
    normal = ss.n_mean_normal(sd, diff, alpha, power, two_sided, groups)
    t_size = ss.n_mean_t(sd, diff, alpha, power, two_sided, groups)
    n = normal if known else t_size
    each = " per group" if groups == 2 else ""
    with right:
        ui.answer(f"n = {n:,}{each}", f"Detects a difference of {fmt(diff)} with power {power:g} at α = {alpha:g} "
                  f"({'two' if two_sided else 'one'}-sided)." + (f" Total: {2 * n:,}." if groups == 2 else ""), "success")
        a, b, c = st.columns(3)
        with a:
            ui.result_card("z-test (σ known)", f"{normal:,}", unit=each.strip())
        with b:
            ui.result_card("t-test (σ estimated)", f"{t_size:,}", unit=each.strip())
        with c:
            ui.result_card("Effect size (Cohen's d)", f"{diff / sd:.3g}", description="δ / σ")
        if known and normal < 30:
            ui.caution(f"The z formula is optimistic at small n. If the analysis will be a t-test, use n = {t_size:,}{each}.")
        if diff / sd < 0.2:
            ui.caution("The effect size is below 0.2, conventionally a small effect. Confirm that a difference this small is of practical significance.")
        sizes = np.unique(np.linspace(2, max(t_size * 2, 12), 60).astype(int))
        line_chart(sizes, [ss.power_t(int(k), diff / sd, alpha, two_sided, groups) for k in sizes],
                   "Power curve (t-test)", f"Sample size (n){each}", "Power (1 − β)", target=power)
        tail = "α/2" if two_sided else "α"
        ui.notes(f"z-test: n = {'2 × ' if groups == 2 else ''}(z₁₋{tail} + z₁₋β)² (σ / δ)². t-test: smallest n whose power from the noncentral t distribution meets the target.",
                 ["Random, independent observations.", "Approximately normal data, or n large enough for the central limit theorem to apply.",
                  "Equal standard deviations and equal group sizes." if groups == 2 else "The reference value is a fixed constant."])


def _size_proportion(left, right, design, conf, alpha, power, two_sided):
    groups = 2 if design == TWO_SAMPLE else 1
    with left:
        if design == ESTIMATE:
            p = ui.number_input("Expected proportion (p)", value=0.5, min_value=0.001, max_value=0.999, step=0.05, format="%.3f",
                                help="p = 0.5 gives the largest, most conservative n.")
            margin = ui.number_input("Margin of error (E)", value=0.05, min_value=0.0001, max_value=0.5, step=0.01, format="%.4f")
            population = _population()
        else:
            p0 = ui.number_input("Group 1 proportion (p₁)" if groups == 2 else "Reference proportion (p₀)", value=0.10,
                                 min_value=0.001, max_value=0.999, step=0.01, format="%.3f")
            p1 = ui.number_input("Group 2 proportion to detect (p₂)" if groups == 2 else "Proportion to detect (p₁)", value=0.20,
                                 min_value=0.001, max_value=0.999, step=0.01, format="%.3f")
    if design == ESTIMATE:
        n = ss.n_prop_margin(p, margin, conf, population)
        with right:
            ui.answer(f"n = {n:,}", f"Gives a {conf * 100:g}% confidence interval for the proportion of about ±{margin:g} when p = {p:g}.", "success")
            _count_caution(n, p)
            st.caption("To demonstrate that a proportion nonconforming is below a limit, use Acceptance Sampling.")
            ui.notes("n = z² p(1 − p) / E², with the finite population correction when N is given.",
                     ["Random, independent observations.", "The normal approximation to the binomial applies."])
        return
    if p0 == p1:
        right.info("The two proportions must differ.")
        return
    n = ss.n_prop_test(p0, p1, alpha, power, two_sided, groups)
    each = " per group" if groups == 2 else ""
    with right:
        ui.answer(f"n = {n:,}{each}", f"Distinguishes {p1:g} from {p0:g} with power {power:g} at α = {alpha:g} "
                  f"({'two' if two_sided else 'one'}-sided)." + (f" Total: {2 * n:,}." if groups == 2 else ""), "success")
        _count_caution(n, min(p0, p1, 1 - p0, 1 - p1))
        ui.notes("Normal approximation for a " + ("two-sample" if groups == 2 else "one-sample") + " z-test of proportions, without continuity correction.",
                 ["Random, independent observations.", "Each observation is binary."])


def _count_caution(n, p):
    if n * min(p, 1 - p) < 5:
        ui.caution("The expected count np or n(1 − p) is below 5, so the normal approximation is poor. Treat this n as a minimum.")


# --- Two-sample tests -------------------------------------------------------
MEANS, VARIANCES, PROPORTIONS = "Means (t-test)", "Variances (F-test)", "Proportions (Fisher's exact test)"
SUMMARY, RAW = "Summary statistics", "Raw data"


def two_sample():
    left, right = page("Two-Sample Tests", "Test whether two independent samples are consistent with equal population means, variances or proportions.", guides.TWO_SAMPLE)
    with left:
        test = ui.radio("Parameter to test", [MEANS, VARIANCES, PROPORTIONS])
        alternative, matters, pooled, robust = "two-sided", 0.0, False, False
        if test == PROPORTIONS:
            alpha = alpha_input()
            one, two = count_sample("Sample 1", "p1", 2, 40), count_sample("Sample 2", "p2", 9, 40)
        else:
            raw = ui.radio("Data input", [SUMMARY, RAW]) == RAW
            if test == MEANS:
                alternative = ALTERNATIVES[ui.radio("Alternative hypothesis (H₁)", ["μ₁ ≠ μ₂", "μ₁ < μ₂", "μ₁ > μ₂"],
                                                    help="Choose before seeing the data.")[3]]
                pooled = ui.radio("Variance assumption", ["Unequal variances (Welch)", "Equal variances (pooled)"],
                                  help="Welch's test is valid whether or not the variances are equal.").startswith("Equal")
            elif raw:
                robust = ui.radio("Test method", ["F-test", "Brown-Forsythe"],
                                  help="Brown-Forsythe is the better choice when the data may not be normal.") == "Brown-Forsythe"
            alpha = alpha_input()
            m1, m2 = (40.0, 44.0) if test == MEANS else (None, None)
            one = measured_sample("Sample 1", "s1", m1, 5.0, 10, "38.2 41.5 36.9 44.0 39.7 35.1 42.8 40.3 47.2 34.3", raw)
            two = measured_sample("Sample 2", "s2", m2, 5.0, 10, "43.1 47.9 39.2 45.5 50.4 41.7 44.8 37.6 46.3 43.5", raw)
            if test == MEANS:
                matters = practical_input()
    if one is None or two is None:
        return
    with right:
        if test == PROPORTIONS:
            _test_proportions(one, two, alpha)
        elif test == VARIANCES:
            _test_variances(one, two, alpha, robust)
        else:
            _test_means(one, two, alpha, alternative, matters, pooled)


ALTERNATIVES = {"≠": "two-sided", "<": "less", ">": "greater"}


def practical_input():
    return ui.number_input("Practical significance threshold (0 = none)", value=0.0, min_value=0.0, format="%g",
                           help="Smallest difference of engineering concern, such as 2 ksi.")


def _test_means(one, two, alpha, alternative, matters, pooled):
    (m1, s1, n1, v1), (m2, s2, n2, v2) = one, two
    try:
        r = ss.compare_means(m1, s1, n1, m2, s2, n2, alpha, pooled, alternative)
    except ValueError as error:
        st.error(str(error))
        return
    sign = {"two-sided": "≠", "less": "<", "greater": ">"}[alternative]
    h0 = {"two-sided": "μ₁ = μ₂", "less": "μ₁ ≥ μ₂", "greater": "μ₁ ≤ μ₂"}[alternative]
    reject = r.p < alpha
    small = matters and abs(r.diff) < matters
    if reject:
        plain = (f"The observed difference of {fmt(abs(r.diff))} is statistically significant but below the practical significance threshold of {fmt(matters)}."
                 if small else "It is not plausible that the samples came from populations with the same mean." if alternative == "two-sided"
                 else f"The data indicate that the mean of population 1 is {'lower' if alternative == 'less' else 'higher'} than that of population 2.")
    else:
        plain = ("The samples could plausibly have come from populations with the same mean." if alternative == "two-sided"
                 else f"There is insufficient evidence that μ₁ {sign} μ₂.")
    decision(reject, h0, f"μ₁ {sign} μ₂", r.p, alpha, plain)
    a, b = st.columns(2)
    with a:
        crit = {"two-sided": "±", "less": "−", "greater": ""}[alternative] + f"{r.crit:.3f}"
        ui.result_card("t statistic", f"{r.t:.3f}", description=f"Critical value {crit}, {r.df:.1f} degrees of freedom.")
        ui.result_card("p-value", p_text(r.p).lstrip("= "), description=f"H₁: μ₁ {sign} μ₂")
    with b:
        kind = "confidence interval" if alternative == "two-sided" else "confidence bound"
        ui.result_card(f"{(1 - alpha) * 100:g}% {kind}, μ₁ − μ₂", limits_text(r.low, r.high), description=f"Observed difference x̄₁ − x̄₂ = {fmt(r.diff)}.")
        ui.result_card("Minimum detectable difference", fmt(ss.detectable_difference(r.se, r.df, alpha, two_sided=alternative == "two-sided")),
                       description="At power 0.80 with these sample sizes and standard deviations.")
    ui.report_interval(f"Difference in means with {(1 - alpha) * 100:g}% {kind}", r.diff, r.low, r.high, 0, "No difference", "μ₁ − μ₂")
    reach = {"less": -r.diff + r.crit * r.se, "greater": r.diff + r.crit * r.se}.get(alternative, max(abs(r.low), abs(r.high)))
    if matters and not reject and reach > matters:
        ui.caution(f"The data do not rule out a difference larger than the practical significance threshold of {fmt(matters)}. A larger sample would be needed.")
    data_cautions("Sample 1", n1, v1)
    data_cautions("Sample 2", n2, v2)
    if pooled and max(s1, s2) > 2 * min(s1, s2):
        ui.caution("One standard deviation is more than twice the other, so the equal variance assumption is doubtful. Consider Welch's test.")
    ui.notes(("Pooled" if pooled else "Welch") + f" two-sample t-test, {'two' if alternative == 'two-sided' else 'one'}-tailed.",
             ["The samples are independent, not paired.",
              "Observations within each sample are independent. Replicate readings on one pipe joint describe that joint, not the population.",
              "Approximately normal data, or n large enough for the central limit theorem to apply."]
             + (["Equal population variances."] if pooled else []))


def _test_variances(one, two, alpha, robust):
    (_, s1, n1, v1), (_, s2, n2, v2) = one, two
    if s1 == 0 or s2 == 0:
        st.error("Both standard deviations must be greater than 0 to test the variances.")
        return
    f, p, low, high = ss.f_test(s1, n1, s2, n2, alpha)
    if robust:
        statistic, p = ss.brown_forsythe(v1, v2)
    reject = p < alpha
    decision(reject, "σ₁² = σ₂²", "σ₁² ≠ σ₂²", p, alpha,
             "It is not plausible that the samples came from populations with the same variance." if reject
             else "The samples could plausibly have come from populations with the same variance.")
    a, b = st.columns(2)
    with a:
        if robust:
            ui.result_card("Brown-Forsythe statistic", f"{statistic:.3f}", description=f"Degrees of freedom 1 and {n1 + n2 - 2}.")
        else:
            ui.result_card("F statistic", f"{f:.3f}", description=f"s₁² / s₂², with {n1 - 1} and {n2 - 1} degrees of freedom.")
    with b:
        ui.result_card("p-value", p_text(p).lstrip("= "), description="H₁: σ₁² ≠ σ₂²")
    if robust:
        ui.result_card("Standard deviation ratio, s₁ / s₂", f"{s1 / s2:.3g}", description=f"s₁ = {fmt(s1)}, s₂ = {fmt(s2)}.")
    else:
        ui.result_card(f"{(1 - alpha) * 100:g}% confidence interval, σ₁ / σ₂", f"{low:.3g} to {high:.3g}",
                       description=f"Ratio of standard deviations. Observed s₁ / s₂ = {s1 / s2:.3g}.")
        ui.report_interval(f"Ratio of standard deviations with {(1 - alpha) * 100:g}% confidence interval", s1 / s2, low, high, 1, "Equal", "σ₁ / σ₂")
        ui.caution("The F-test is sensitive to non-normal data. " + ("Use Brown-Forsythe if normality is doubtful." if v1 is not None
                   else "If normality is doubtful, enter the raw data and use Brown-Forsythe."))
    data_cautions("Sample 1", n1, v1)
    data_cautions("Sample 2", n2, v2)
    ui.notes("Brown-Forsythe test (Levene's test centered on the median)." if robust else "Two-tailed F-test for equality of variances.",
             ["The samples are independent, not paired.", "Observations within each sample are independent."]
             + ([] if robust else ["Both populations are normally distributed."]))


def _test_proportions(one, two, alpha):
    (x1, n1), (x2, n2) = one, two
    p, low, high = ss.compare_props(x1, n1, x2, n2, 1 - alpha)
    reject = p < alpha
    decision(reject, "p₁ = p₂", "p₁ ≠ p₂", p, alpha,
             "It is not plausible that the samples came from populations with the same proportion." if reject
             else "The samples could plausibly have come from populations with the same proportion.")
    a, b = st.columns(2)
    with a:
        ui.result_card("Sample proportions", f"{x1 / n1:.3f}, {x2 / n2:.3f}", description="p̂₁ and p̂₂")
    with b:
        ui.result_card("p-value", p_text(p).lstrip("= "), description="H₁: p₁ ≠ p₂")
    ui.result_card(f"{(1 - alpha) * 100:g}% confidence interval, p₁ − p₂", f"{low:.3f} to {high:.3f}", description="Newcombe's method.")
    ui.report_interval(f"Difference in proportions with {(1 - alpha) * 100:g}% confidence interval", x1 / n1 - x2 / n2, low, high, 0, "No difference", "p₁ − p₂")
    if min(n1, n2) < 30:
        ui.caution("With n below 30, the test has power only for large differences in proportion.")
    ui.notes("Fisher's exact test, two-tailed. The confidence interval uses Newcombe's method, so it can disagree slightly with the test near α. The decision follows the test.",
             ["The samples are independent.", "Random sampling within each population."])


# --- One-sample test and confidence interval --------------------------------
def interval_card(mean, sd, n, conf):
    """Explain that a confidence interval for a mean doesn't describe individual values."""
    level = f"{conf * 100:g}%"
    low, high = ss.mean_interval(mean, sd, n, conf)
    k = ss.tolerance_k(n, 0.95, conf)
    ui.insight_box("What the confidence interval does and does not mean", f"""
        <p><strong>Common misuse:</strong> a {level} confidence interval does <strong>not</strong> mean that {level} of the population lies within the interval.</p>
        <p>It is a measure of the uncertainty in the estimated <strong>mean</strong>, not of the variation in the population. Its width depends on s / √n, so it
        shrinks toward zero as n increases, while the standard deviation of the population stays the same.</p>
        <p><strong>For this sample:</strong></p>
        <ul style="padding-left: 20px;">
            <li>{level} confidence interval for the mean: <strong>{fmt(low)} to {fmt(high)}</strong></li>
            <li>Tolerance interval expected to contain at least 95% of individual values, at {level} confidence: <strong>{fmt(mean - k * sd)} to {fmt(mean + k * sd)}</strong></li>
        </ul>
        <p>To describe individual values, use <strong>Tolerance Intervals</strong> under Advanced tools. It assumes a normally distributed population.</p>
        <p><strong>Interpretation of {level}:</strong> if sampling were repeated many times, about {level} of the intervals calculated this way would contain the
        true mean. It is not the probability that this particular interval contains it.</p>
    """)


def one_sample():
    left, right = page("One-Sample Test and Confidence Interval", "Confidence interval for a mean or proportion, with an optional test against a reference value.",
                       guides.ONE_SAMPLE)
    with left:
        mean = ui.radio("Parameter", ["Mean", "Proportion"]) == "Mean"
        if mean:
            raw = ui.radio("Data input", [SUMMARY, RAW]) == RAW
            data = measured_sample("Sample", "ci", 40.0, 3.5, 10, "38.2 41.5 36.9 44.0 39.7 35.1 42.8 40.3 44.9 36.6", raw)
        else:
            data = count_sample("Sample", "c", 3, 40)
        conf = conf_input()
        ref, alternative, matters = None, "two-sided", 0.0
        symbol = "μ" if mean else "p"
        if ui.checkbox("Test against a reference value", value=mean, key=f"ref_{mean}"):
            if mean:
                ref = ui.number_input("Reference value (μ₀)", value=42.0, format="%g")
            else:
                ref = ui.number_input("Reference proportion (p₀)", value=0.05, min_value=0.0001, max_value=0.9999, step=0.01, format="%.4f")
            options = [f"{symbol} ≠ {symbol}₀", f"{symbol} < {symbol}₀", f"{symbol} > {symbol}₀"]
            alternative = ALTERNATIVES[ui.radio("Alternative hypothesis (H₁)", options, index=1 if mean else 0, key=f"alt_{mean}",
                                                help="For yield strength against a specified minimum, use μ < μ₀. Use ≠ when either "
                                                     "direction is of concern. Choose before seeing the data.")[2]]
            if mean:
                matters = practical_input()
    if data is None:
        return
    side = {"less": "upper", "greater": "lower"}.get(alternative, "two-sided")
    level = f"{conf * 100:g}%"
    alpha = round(1 - conf, 10)
    with right:
        if mean:
            estimate, sd, n, values = data
            low, high = ss.mean_interval(estimate, sd, n, conf, side)
            both = ss.mean_interval(estimate, sd, n, conf)
            if ref is not None and sd == 0:
                st.error("The standard deviation is 0, so the t statistic is undefined.")
                return
        else:
            x, n = data
            estimate = x / n
            low, high = ss.exact_prop_interval(x, n, conf, side)
            low, high = (-math.inf if side == "upper" else low), (math.inf if side == "lower" else high)
            both = ss.exact_prop_interval(x, n, conf)
        if ref is None:
            ui.answer(f"{level} confidence interval: {limits_text(*both)}", f"Point estimate {'x̄' if mean else 'p̂'} = {fmt(estimate)}, n = {n:,}.", "success")
        else:
            if mean:
                t = (estimate - ref) / (sd / math.sqrt(n))
                p = ss.t_p_value(t, n - 1, alternative)
            else:
                p = ss.binomial_p_value(x, n, ref, alternative)
            sign = {"two-sided": "≠", "less": "<", "greater": ">"}[alternative]
            null = {"two-sided": "=", "less": "≥", "greater": "≤"}[alternative]
            reject = p < alpha
            if reject and matters and abs(estimate - ref) < matters:
                plain = f"The difference of {fmt(abs(estimate - ref))} is statistically significant but below the practical significance threshold of {fmt(matters)}."
            elif reject:
                plain = f"The sample is not consistent with {symbol} {null} {fmt(ref)}."
            else:
                plain = f"The sample is consistent with {symbol} {null} {fmt(ref)}."
            decision(reject, f"{symbol} {null} {fmt(ref)}", f"{symbol} {sign} {fmt(ref)}", p, alpha, plain)
            a, b = st.columns(2)
            with a:
                if mean:
                    crit = ss.stats.t.ppf(1 - (alpha / 2 if side == "two-sided" else alpha), n - 1)
                    mark = {"two-sided": "±", "less": "−", "greater": ""}[alternative]
                    ui.result_card("t statistic", f"{t:.3f}", description=f"Critical value {mark}{crit:.3f}, {n - 1} degrees of freedom.")
                else:
                    ui.result_card("Sample proportion (p̂)", f"{estimate:.4g}", description=f"{x} of {n:,}.")
            with b:
                ui.result_card("p-value", p_text(p).lstrip("= "), description=f"H₁: {symbol} {sign} {fmt(ref)}")
            if side != "two-sided":
                ui.result_card(f"{level} one-sided confidence bound", limits_text(low, high), description=f"H₀ is rejected when this bound excludes {fmt(ref)}.")
            if mean and matters and not reject:
                reach = {"less": ref - both[0], "greater": both[1] - ref}.get(alternative, max(ref - low, high - ref))
                if reach > matters:
                    ui.caution(f"The confidence interval includes values more than the practical significance threshold of {fmt(matters)} from μ₀. A larger sample would be needed to exclude them.")
        ui.result_card(f"{level} two-sided confidence interval", limits_text(*both), description=f"For the population {'mean' if mean else 'proportion'}.")
        if both[0] < both[1]:
            shown = both if ref is None else (low, high)
            ui.report_interval(f"Estimated {'mean' if mean else 'proportion'} with {level} " + ("confidence interval" if side == "two-sided" else "one-sided confidence bound"),
                               estimate, *shown, ref, "" if ref is None else f"{symbol}₀ = {fmt(ref)}", symbol)
        if mean:
            data_cautions("Sample", n, values)
            if sd > 0:
                interval_card(estimate, sd, n, conf)
            ui.notes("x̄ ± t · s / √n with n − 1 degrees of freedom, and the one-sample t-test.",
                     ["Independent observations.", "Approximately normal data, or n large enough for the central limit theorem to apply.",
                      "The interval is for the population mean, not for individual values. Use Tolerance Intervals for those."])
        else:
            ui.notes("Clopper-Pearson exact interval and exact binomial test.", ["Random, independent observations.", "The population is at least 10 times the sample size."])


# --- Acceptance sampling ----------------------------------------------------
def acceptance():
    left, right = page("Acceptance Sampling", "Sample size to demonstrate, at a stated confidence level, that the proportion nonconforming does not exceed a limit.",
                       guides.ACCEPTANCE)
    with left:
        limit = ui.number_input("Maximum proportion nonconforming (p)", value=0.05, min_value=0.001, max_value=0.99, step=0.01, format="%.3f")
        conf = conf_input()
        allowed = int(ui.number_input("Acceptance number (c)", value=0, min_value=0, max_value=50, step=1,
                                      help="Maximum nonconforming items allowed in the sample. Set it before sampling."))
        population = int(ui.number_input("Lot size (N), 0 if large", value=0, min_value=0, max_value=20000, step=1,
                                         help="Uses the hypergeometric distribution. Leave 0 if N is at least 10 times n.")) or None
        ui.insight_box("Do not stop sampling early", guides.STOPPING_EARLY)
    n = ss.n_acceptance(limit, conf, allowed, population)
    with right:
        if n is None:
            ui.answer("No valid sampling plan", "No sample from this lot size can demonstrate the limit with this acceptance number.", "danger")
        else:
            ui.answer(f"n = {n:,}, c = {allowed}", f"With {allowed} {'or fewer ' if allowed else ''}nonconforming in {n:,}, the proportion nonconforming is at most "
                      f"{limit:g} at {conf * 100:g}% confidence. It does not demonstrate zero nonconforming items in the population.", "success")
            if allowed == 0 and population is None:
                if abs(conf - 0.95) < 1e-9:
                    ui.result_card("Rule of three", f"{math.ceil(3 / limit - 1e-9):,}", description="Approximation n ≈ 3 / p, for 95% confidence and c = 0.")
                sizes = np.unique(np.linspace(1, max(n * 1.4, 10), 80).astype(int))
                line_chart(sizes, 1 - (1 - limit) ** sizes, f"Probability of at least one nonconforming item when p = {limit:g}",
                           "Sample size (n)", "Probability", target=conf, mark=(n, 1 - (1 - limit) ** n, f"n = {n:,}"))
        st.subheader("Upper confidence bound for a completed sample")
        a, b = st.columns(2)
        with a:
            done = int(ui.number_input("Items inspected", value=n or 20, min_value=1, step=1))
        with b:
            found = int(ui.number_input("Nonconforming items found", value=0, min_value=0, step=1))
        if found > done:
            st.error("The number nonconforming can't exceed the number sampled.")
        else:
            upper = ss.exact_prop_interval(found, done, conf, "upper")[1]
            ui.result_card(f"{conf * 100:g}% upper confidence bound on p", f"{upper:.4f}",
                           description="Clopper-Pearson, one-sided." + (" Does not use the lot size." if population else ""),
                           variant="success" if found <= allowed and n and done >= n else "warning")
            if n and done < n and found <= allowed:
                ui.caution(f"The sample is incomplete: {done:,} of the {n:,} planned items. Complete the plan before drawing a conclusion. "
                           "Do not use this bound to decide when to stop.")
            if n and done > n and found <= allowed:
                ui.caution(f"More items were inspected than the {n:,} planned. If items were added after seeing the results, the stated confidence level does not apply.")
        if found > allowed:
            ui.caution("The acceptance number has been exceeded. Extending the sample until it passes does not preserve the stated confidence level.")
        ui.notes("Smallest n for which P(X ≤ c) ≤ α, from the binomial distribution, or the hypergeometric when N is given.",
                 ["Random sampling from a single population. Locations selected for other reasons, such as anomaly digs, may not be representative.",
                  "Each item is classified correctly.", "n and c are fixed before sampling."])


# --- Bayesian updating ------------------------------------------------------
def bayesian():
    left, right = page("Bayesian Updating", "Posterior probability of a hypothesis or a proportion after each test result.", guides.BAYESIAN)
    with left:
        binary = ui.radio("Model", ["Hypothesis (sequential testing)", "Proportion (beta-binomial)"],
                          help="Hypothesis: for example, yield strength is at least 42 ksi. Proportion: for example, the proportion nonconforming.").startswith("H")
    (_sequential if binary else _beta)(left, right)


def _sequential(left, right):
    prior_kw = dict(min_value=0.001, max_value=0.999, step=0.05, format="%.3f")
    with left:
        prior = ui.number_input("Prior probability, P(H)", value=0.10, **prior_kw)
        hit = ui.number_input("P(pass | H true)", value=0.60, **prior_kw)
        false = ui.number_input("P(pass | H false)", value=0.40, help="False positive rate, from tool qualification data if available.", **prior_kw)
        target = ui.number_input("Target posterior probability", value=0.95, min_value=0.5, max_value=0.999, step=0.01, format="%.3f")
        passes = int(ui.number_input("Passing tests to date", value=0, min_value=0, max_value=10000, step=1))
        fails = int(ui.number_input("Failing tests to date", value=0, min_value=0, max_value=10000, step=1))
    now = ss.sequential_posterior(prior, hit, false, passes, fails)
    total = ss.passes_needed(prior, hit, false, target, fails)
    with right:
        if hit <= false:
            ui.answer("Passing tests provide no evidence for H", "P(pass | H true) must exceed P(pass | H false).", "danger")
            return
        if now >= target - 1e-12:
            ui.answer(f"Posterior probability = {now:.3f}", f"Meets the target of {target:g}.", "success")
        elif total is None:
            ui.answer("Target not attainable", "More than 100,000 passing tests would be required.", "danger")
        else:
            ui.answer(f"{total - passes:,} additional passing test{'s' if total - passes != 1 else ''} required",
                      f"Current posterior probability = {now:.3f}. It reaches {target:g} at {total:,} passing tests in total, with no {'further ' if fails else ''}failures.", "default")
        end = max(total or 0, passes, 5) + 2
        ks = np.unique(np.linspace(0, end, min(end + 1, 80)).astype(int))
        mark = (total, ss.sequential_posterior(prior, hit, false, total, fails), f"n = {total:,}") if total else None
        line_chart(ks, [ss.sequential_posterior(prior, hit, false, int(k), fails) for k in ks],
                   "Posterior probability by number of passing tests", "Passing tests", "P(H | data)", target=target, mark=mark)
        st.subheader("Sensitivity to the prior")
        rows = pd.DataFrame([{"Prior P(H)": f"{p:g}", "Passing tests required": ss.passes_needed(p, hit, false, target, fails)}
                             for p in sorted({0.05, 0.1, 0.2, 0.3, 0.5, prior})])
        st.dataframe(rows, hide_index=True, width="stretch")
        ui.result_table("Sensitivity to the prior", rows)
        if prior > 0.3:
            ui.caution("A prior above 0.3 should be supported by documented evidence, such as manufacturing or operating records.")
        ui.caution("Tests are assumed conditionally independent. Systematic tool bias or replicate readings on the same pipe joint violate this and overstate the posterior.")
        ui.notes("Bayes' theorem applied sequentially, with each posterior used as the next prior.",
                 ["H is either true or false for the whole population (homogeneous population).", "Test errors are conditionally independent.",
                  "The prior, target and stopping rule are fixed before testing."])


def _beta(left, right):
    with left:
        a = ui.number_input("Prior α", value=0.5, min_value=0.01, help="Beta(0.5, 0.5) is the Jeffreys prior.")
        b = ui.number_input("Prior β", value=0.5, min_value=0.01)
        n = int(ui.number_input("Sampled to date (n)", value=10, min_value=0, step=1, key="beta_n"))
        x = int(ui.number_input("Nonconforming to date (x)", value=0, min_value=0, step=1, key="beta_x"))
        limit = ui.number_input("Maximum proportion nonconforming (p)", value=0.05, min_value=0.001, max_value=0.99, step=0.01, format="%.3f")
        target = ui.number_input("Target posterior probability", value=0.95, min_value=0.5, max_value=0.999, step=0.01, format="%.3f")
    if x > n:
        left.error("The number nonconforming can't exceed the number sampled.")
        return
    above = ss.beta_prob_above(limit, a, b, x, n)
    with right:
        try:
            more = ss.clean_samples_needed(limit, a, b, x, n, target)
        except ValueError:
            st.error("More than 10 million samples would be required.")
            return
        if more == 0:
            ui.answer(f"P(p ≤ {limit:g}) = {1 - above:.3f}", f"Meets the target of {target:g}.", "success")
        else:
            ui.answer(f"{more:,} additional conforming sample{'s' if more != 1 else ''} required",
                      f"Current P(p ≤ {limit:g}) = {1 - above:.3f}. It reaches {target:g} at n = {n + more:,}, with no further nonconforming items.", "default")
        c, d = st.columns(2)
        with c:
            ui.result_card(f"P(p > {limit:g})", f"{above:.3f}", description="Posterior probability that the limit is exceeded.")
        with d:
            ui.result_card("Posterior distribution", f"Beta({a + x:g}, {b + n - x:g})", description=f"Posterior mean {(a + x) / (a + b + n):.4f}.")
        ks = np.unique(np.linspace(0, max(more, 10) * 1.2, 80).astype(int))
        line_chart(n + ks, [1 - ss.beta_prob_above(limit, a, b, x, n + int(k)) for k in ks],
                   f"P(p ≤ {limit:g}) with no further nonconforming items", "Total sample size (n)", "Posterior probability", target=target,
                   mark=(n + more, 1 - ss.beta_prob_above(limit, a, b, x, n + more), f"n = {n + more:,}") if more else None)
        st.subheader("Sensitivity to the prior")
        rows = [{"Prior": name, "Total n required": n + ss.clean_samples_needed(limit, pa, pb, x, n, target)}
                for name, pa, pb in [("Jeffreys, Beta(0.5, 0.5)", .5, .5), ("Uniform, Beta(1, 1)", 1, 1), (f"Specified, Beta({a:g}, {b:g})", a, b)]]
        rows = pd.DataFrame(rows + [{"Prior": "None (Acceptance Sampling, exact binomial)", "Total n required": ss.n_acceptance(limit, target, x)}])
        st.dataframe(rows, hide_index=True, width="stretch")
        ui.result_table("Sensitivity to the prior", rows)
        if a / (a + b) < 0.1 and a + b > 2:
            ui.caution("This prior is informative and favors a low proportion. Document the evidence for it.")
        ui.notes("Beta-binomial conjugate updating: Beta(α, β) becomes Beta(α + x, β + n − x).",
                 ["Random sampling from a single population.", "The prior is fixed before sampling and can be justified."])


PAGES = {
    "Sample Size Determination": sample_size,
    "Two-Sample Tests": two_sample,
    "One-Sample Test and Confidence Interval": one_sample,
    "Acceptance Sampling": acceptance,
    "Bayesian Updating": bayesian,
}
