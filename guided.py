"""Guided pages for the most common sampling questions. They follow paper/sampling_plan2.qmd."""
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import sampling_stats as ss
import ui

LINE = "#4F46E5"
INK = "#334155"


def fmt(x):
    return f"{x:,.4g}" if abs(x) < 1e4 else f"{x:,.0f}"


def pct(x, digits=1):
    return f"{x * 100:.{digits}f}%"


def p_text(p):
    return "less than 0.001" if p < 0.001 else f"{p:.3f}"


def page(title, caption):
    st.title(title)
    st.caption(caption)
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
    st.plotly_chart(fig, width="stretch")


def confidence_input(label="Confidence level (%)", key=None):
    return ui.number_input(label, value=95.0, min_value=50.0, max_value=99.9, step=1.0, key=key) / 100


def measured_sample(name, key, mean, sd, n, raw_text, raw):
    """Read one sample as pasted values or as summary numbers. Returns (mean, sd, n, values) or None."""
    if raw:
        text = ui.text_area(f"{name} values", value=raw_text, key=f"{key}_raw", height=130,
                            help="Paste a column from a spreadsheet, or separate values with spaces or commas.")
        values, rejected = ss.parse_values(text)
        if rejected:
            st.error(f"{name}: these entries aren't plain numbers: {', '.join(rejected[:5])}. "
                     "Correct or remove them to see a result. Write 42,100 as 42100.")
            return None
        if len(values) < 2:
            st.info(f"{name} needs at least 2 values.")
            return None
        st.caption(f"{len(values)} values, mean {fmt(values.mean())}, standard deviation {fmt(values.std(ddof=1))}")
        return float(values.mean()), float(values.std(ddof=1)), len(values), values
    m = ui.number_input(f"{name} mean", value=mean, key=f"{key}_m", format="%g")
    s = ui.number_input(f"{name} standard deviation", value=sd, min_value=0.0, key=f"{key}_s", format="%g")
    k = ui.number_input(f"{name} number of measurements", value=n, min_value=2, step=1, key=f"{key}_n")
    return m, s, int(k), None


def count_sample(name, key, x, n):
    trials = ui.number_input(f"{name} number tested", value=n, min_value=1, step=1, key=f"{key}_t")
    found = ui.number_input(f"{name} number found", value=x, min_value=0, step=1, key=f"{key}_x",
                            help="How many had the result you are counting, such as an inconsistent pipe.")
    if found > trials:
        st.error(f"{name}: the number found can't be larger than the number tested.")
        return None
    return int(found), int(trials)


def data_cautions(name, n, values):
    if n < 5:
        ui.caution(f"{name} has only {n} measurements. The standard deviation is very uncertain at this size, "
                   "so treat the result as a rough guide.")
    if values is not None:
        odd = ss.outliers(values)
        if len(odd):
            ui.caution(f"{name} has possible outliers: {', '.join(fmt(v) for v in odd[:5])}. Check them for recording "
                       "errors. Don't remove one only because it looks unusual.")


# --- 1. Sample size ---------------------------------------------------------
def sample_size():
    left, right = page("How many samples do I need?",
                       "Find the sample size before you collect data. The starting values are the paper's yield strength example.")
    with left:
        kind = ui.radio("What will you record for each sample?", ["A measurement", "Pass or fail"])
        goal = ui.radio("What do you want to do?",
                        ["Compare two groups", "Compare one group with a reference value", "Estimate a value"])
        two_sided = True
        if goal != "Estimate a value":
            two_sided = ui.radio("Which differences matter?", ["Either direction", "One direction only"],
                                 help="For yield strength against a specified minimum, choose one direction only. Decide before seeing any data.") == "Either direction"
        conf = confidence_input()
        power = None
        if goal != "Estimate a value":
            power = ui.number_input("Power (%)", value=80.0, min_value=50.0, max_value=99.9, step=5.0,
                                    help="The chance of detecting the difference if it is real. 80% is the usual minimum.") / 100
    alpha = 1 - conf
    groups = 2 if goal == "Compare two groups" else 1
    try:
        if kind == "A measurement":
            _size_measurement(left, right, goal, conf, alpha, power, two_sided, groups)
        else:
            _size_pass_fail(left, right, goal, conf, alpha, power, two_sided, groups)
    except ValueError as error:
        right.error(str(error))


def _population(left):
    with left:
        size = ui.number_input("Population size (0 if large or unknown)", value=0, min_value=0, step=1,
                               help="This only matters when you would sample more than about 10% of the population.")
    return int(size) if size > 1 else None


def _size_measurement(left, right, goal, conf, alpha, power, two_sided, groups):
    with left:
        sd = ui.number_input("Expected standard deviation", value=6.0, min_value=1e-9, format="%g",
                             help="From past data, industry data or a small pilot sample.")
        known = ui.radio("Where does that standard deviation come from?",
                         ["Well established (industry or historical data)", "A guess or a small pilot sample"],
                         help="With a well established value the paper's normal formula applies. Otherwise the size "
                              "allows for estimating it from your sample.").startswith("Well")
        label = "Margin of error you can accept (±)" if goal == "Estimate a value" else "Smallest difference you need to detect"
        diff = ui.number_input(label, value=3.0, min_value=1e-9, format="%g")
    if goal == "Estimate a value":
        population = _population(left)
        n = ss.n_mean_margin(sd, diff, conf, population, sd_known=known)
        with right:
            ui.answer(f"Take {n:,} samples",
                      f"The {conf * 100:g}% confidence interval for the average should then be about ±{fmt(diff)} or narrower, if the standard deviation is close to {fmt(sd)}.",
                      "success")
            sizes = np.unique(np.linspace(2, max(n * 2, 12), 60).astype(int))
            half = [-(ss.mean_interval(0, sd, int(k), conf)[0]) for k in sizes]
            line_chart(sizes, half, "Margin of error by sample size (large population)", "Number of samples",
                       "Margin of error (±)", percent=False)
            ui.notes("Smallest n for which critical value × SD / √n is within the margin. The critical value is z when "
                     "the SD is well established and t otherwise. A finite population correction applies when you give a population size.",
                     ["Samples are chosen at random and are independent.", f"The standard deviation is about {fmt(sd)}."])
        return
    normal = ss.n_mean_normal(sd, diff, alpha, power, two_sided, groups)
    t_size = ss.n_mean_t(sd, diff, alpha, power, two_sided, groups)
    n = normal if known else t_size
    with right:
        each = " in each group" if groups == 2 else ""
        total = f" That is {2 * n:,} in total." if groups == 2 else ""
        ui.answer(f"Take {n:,} samples{each}",
                  f"Your chance of detecting a true difference of {fmt(diff)} would be {power * 100:g}%, at {conf * 100:g}% confidence.{total}",
                  "success")
        a, b = st.columns(2)
        with a:
            ui.result_card("Standard deviation well established", f"{normal:,}", unit="samples" + each,
                           description=f"Normal formula, Equation {5 if groups == 2 else 6} in the paper.")
        with b:
            ui.result_card("Standard deviation estimated from the sample", f"{t_size:,}", unit="samples" + each,
                           description="Exact t-test calculation.")
        if known and normal < 30:
            ui.caution(f"At small sizes the normal formula is slightly optimistic. If you will analyze the data with a t-test, use {t_size:,}.")
        if diff / sd < 0.2:
            ui.caution("The difference is under 0.2 standard deviations, which is very small. Check that a difference "
                       "this size matters in practice, because it drives the sample size.")
        sizes = np.unique(np.linspace(2, max(t_size * 2, 12), 60).astype(int))
        line_chart(sizes, [ss.power_t(int(k), diff / sd, alpha, two_sided, groups) for k in sizes],
                   "Chance of detecting the difference (t-test)", "Samples" + each, "Power", target=power)
        ui.notes("n = (z for confidence + z for power)² × (SD / difference)², doubled per group when comparing two groups. "
                 "The t-test size is the smallest n whose noncentral t power reaches the target.",
                 ["Samples are random and independent.", "Measurements are roughly normal, or the sample is large enough for the average to be.",
                  "Both groups have the same standard deviation and the same number of samples." if groups == 2
                  else "The reference value is fixed and has no error of its own."])


def _size_pass_fail(left, right, goal, conf, alpha, power, two_sided, groups):
    with left:
        if goal == "Estimate a value":
            p = ui.number_input("Expected percentage (%)", value=50.0, min_value=0.1, max_value=99.9,
                                help="Use 50% if you have no idea. It gives the largest sample.") / 100
            margin = ui.number_input("Margin of error you can accept (± percentage points)", value=5.0,
                                     min_value=0.01, max_value=50.0) / 100
        else:
            p0 = ui.number_input("Reference percentage (%)" if groups == 1 else "Percentage in group 1 (%)",
                                 value=10.0, min_value=0.1, max_value=99.9) / 100
            p1 = ui.number_input("Percentage you need to be able to detect (%)" if groups == 1
                                 else "Percentage in group 2 you need to detect (%)",
                                 value=20.0, min_value=0.1, max_value=99.9) / 100
    if goal == "Estimate a value":
        population = _population(left)
        n = ss.n_prop_margin(p, margin, conf, population)
        with right:
            ui.answer(f"Take {n:,} samples", f"The {conf * 100:g}% confidence interval should be about ±{margin * 100:g} "
                      f"percentage points if the true percentage is near {pct(p)}.", "success")
            _count_caution(n, p)
            st.caption("To show that a defect rate is below a limit, use “How many clean samples do I need?” instead.")
            ui.notes("n = z² × p × (1 − p) / margin², with a finite population correction when you give a population size.",
                     ["Samples are random and independent.", "The normal approximation holds, so the percentage isn't close to 0% or 100%."])
        return
    if p0 == p1:
        right.info("Enter two different percentages.")
        return
    n = ss.n_prop_test(p0, p1, alpha, power, two_sided, groups)
    with right:
        each = " in each group" if groups == 2 else ""
        ui.answer(f"Take {n:,} samples{each}", f"Your chance of telling {pct(p1)} from {pct(p0)} would be about {power * 100:g}%, "
                  f"at {conf * 100:g}% confidence." + (f" That is {2 * n:,} in total." if groups == 2 else ""), "success")
        _count_caution(n, min(p0, p1, 1 - p0, 1 - p1))
        ui.notes("Normal approximation for " + ("the difference between two percentages." if groups == 2 else "one percentage against a reference."),
                 ["Samples are random and independent.", "Each result is clearly a pass or a fail."])


def _count_caution(n, p):
    if n * min(p, 1 - p) < 5:
        ui.caution("Fewer than 5 of the less common result are expected, so this formula is only approximate. Collect more if you can.")


# --- 2. Two samples ---------------------------------------------------------
def two_samples():
    left, right = page("Could my two samples come from the same population?",
                       "Check whether the difference you see is more than chance would explain. The starting values are the paper's example.")
    with left:
        source = ui.radio("What do you have?", ["Mean and standard deviation", "All the measurements", "Pass or fail counts"])
        conf = confidence_input()
        if source == "Pass or fail counts":
            one = count_sample("Sample 1", "p1", 2, 40)
            two = count_sample("Sample 2", "p2", 9, 40)
        else:
            raw = source == "All the measurements"
            one = measured_sample("Sample 1", "s1", 40.0, 5.0, 10, "38.2 41.5 36.9 44.0 39.7 35.1 42.8 40.3 47.2 34.3", raw)
            two = measured_sample("Sample 2", "s2", 44.0, 5.0, 10, "43.1 47.9 39.2 45.5 50.4 41.7 44.8 37.6 46.3 43.5", raw)
            matters = ui.number_input("Smallest difference that matters in practice (0 to skip)", value=0.0, min_value=0.0, format="%g",
                                      help="For example 2 ksi. A smaller difference is treated as consistent even if it is statistically significant.")
            pooled = ui.checkbox("Assume both populations have the same spread", value=False,
                                 help="On: the pooled t-test in Equation 4 of the paper. Off: Welch's test, which is safer when "
                                      "the spreads or sample sizes differ. They give the same result when both match.")
    if one is None or two is None:
        return
    alpha = 1 - conf
    with right:
        if source == "Pass or fail counts":
            _compare_counts(one, two, conf, alpha)
        else:
            _compare_measurements(one, two, conf, alpha, matters, pooled)


def _compare_counts(one, two, conf, alpha):
    (x1, n1), (x2, n2) = one, two
    p, low, high = ss.compare_props(x1, n1, x2, n2, conf)
    if p < alpha:
        ui.answer("It isn't plausible that they came from the same population",
                  f"The percentages are {pct(x1 / n1)} and {pct(x2 / n2)}. A gap this large would be unusual if the true percentages were equal (p = {p_text(p)}).", "danger")
    else:
        ui.answer("They could have come from the same population",
                  f"The percentages are {pct(x1 / n1)} and {pct(x2 / n2)}. Chance alone could explain the gap (p = {p_text(p)}). "
                  "This doesn't prove that the populations are the same.", "warning")
    ui.result_card(f"{conf * 100:g}% interval for the difference", f"{low * 100:.1f} to {high * 100:.1f}", unit="percentage points",
                   description="Sample 1 minus sample 2. True differences in this range are consistent with your data.")
    ui.result_card("P-value", p_text(p), description="Fisher's exact test, two-sided.")
    if min(n1, n2) < 30:
        ui.caution("With fewer than 30 tested in a sample, only large differences in percentage can be detected.")
    ui.notes("Fisher's exact test. The interval uses Newcombe's method, so near the threshold the two can disagree slightly. The answer follows the test.",
             ["The two samples are independent of each other.", "Items within each sample are chosen at random."])


def _compare_measurements(one, two, conf, alpha, matters, pooled):
    (m1, s1, n1, v1), (m2, s2, n2, v2) = one, two
    if s1 == 0 and s2 == 0:
        st.error("Both samples have a standard deviation of 0, so they can't be compared with a t-test.")
        return
    r = ss.compare_means(m1, s1, n1, m2, s2, n2, alpha, pooled)
    detect = ss.detectable_difference(r.se, r.df, alpha)
    checks = []
    if s1 > 0 and s2 > 0:
        checks.append(("spread", ss.compare_spread_raw(v1, v2) if v1 is not None else ss.compare_spread_summary(s1, n1, s2, n2)))
    if v1 is not None:
        checks.append(("overall shape", ss.compare_shape(v1, v2)))
    # The supporting checks share one alpha, so extra tests add little to the false alarm rate.
    failed = [name for name, p in checks if p < alpha / len(checks)]
    gap = f"The averages are {fmt(m1)} and {fmt(m2)}, a difference of {fmt(abs(r.diff))}."
    if r.p < alpha and matters and abs(r.diff) < matters:
        ui.answer("Statistically different, but by less than you said matters",
                  f"{gap} That is more than chance would explain (p = {p_text(r.p)}) but smaller than {fmt(matters)}.", "warning")
    elif r.p < alpha:
        ui.answer("It isn't plausible that they came from the same population",
                  f"{gap} A gap this large would be unusual if the population averages were equal (p = {p_text(r.p)}).", "danger")
    elif failed:
        ui.answer("The averages are consistent, but the samples differ in another way",
                  f"{gap} Chance could explain that (p = {p_text(r.p)}), but the {' and '.join(failed)} of the samples "
                  f"{'differ' if len(failed) > 1 else 'differs'} by more than expected. They may not come from the same population.", "danger")
    else:
        ui.answer("They could have come from the same population",
                  f"{gap} Chance alone could explain that (p = {p_text(r.p)}). This doesn't prove that the populations are the same.", "warning")
    if matters and r.p >= alpha and max(abs(r.low), abs(r.high)) > matters:
        ui.caution(f"The data can't rule out a true difference larger than {fmt(matters)}, the size you said matters. More samples would narrow this down.")
    if matters and r.p < alpha and abs(r.diff) < matters < max(abs(r.low), abs(r.high)):
        ui.caution(f"The interval still includes differences larger than {fmt(matters)}, so more samples would make this conclusion firmer.")
    a, b = st.columns(2)
    with a:
        ui.result_card(f"{conf * 100:g}% interval for the difference", f"{fmt(r.low)} to {fmt(r.high)}",
                       description="Sample 1 minus sample 2. True differences in this range are consistent with your data.")
        ui.result_card("t statistic", f"{r.t:.2f}", description=f"Critical value ±{r.crit:.2f} with {r.df:.1f} degrees of freedom.")
    with b:
        ui.result_card("Difference these sizes could detect", fmt(detect),
                       description="A true difference this large would be detected 80% of the time. Smaller ones could easily be missed.")
        for name, p in checks:
            ui.result_card(f"Same {name}?", "Differs" if name in failed else "No evidence of a difference",
                           description=f"p = {p_text(p)}, compared with {alpha / len(checks):.3g}.")
    data_cautions("Sample 1", n1, v1)
    data_cautions("Sample 2", n2, v2)
    if pooled and "spread" in failed:
        ui.caution("The spreads look different, so the same-spread assumption is doubtful. Turn it off to use Welch's test.")
    spread_test = "the Brown-Forsythe test" if v1 is not None else "an F-test, which is sensitive to data that isn't normal"
    ui.notes(f"{'Pooled' if pooled else 'Welch'} two-sample t-test for the averages, two-sided. Spread is compared with {spread_test}."
             + (" Shape is compared with the Kolmogorov-Smirnov test, which has little power for small samples." if v1 is not None else ""),
             ["The two samples are independent of each other, not before-and-after pairs.",
              "Measurements within a sample are independent. Repeat readings on one pipe describe that pipe, not the whole population.",
              "Measurements are roughly normal, or the samples are large enough for the averages to be."])


# --- 3. Confidence interval -------------------------------------------------
def confidence():
    left, right = page("What is the confidence interval for my sample?",
                       "See how precise your estimate is, and whether a reference value such as SMYS is consistent with it. The starting values are the paper's example.")
    with left:
        source = ui.radio("What do you have?", ["Mean and standard deviation", "All the measurements", "Pass or fail counts"])
        counts = source == "Pass or fail counts"
        conf = confidence_input()
        if counts:
            data = count_sample("Sample", "c", 3, 40)
        else:
            data = measured_sample("Sample", "ci", 40.0, 3.5, 10, "38.2 41.5 36.9 44.0 39.7 35.1 42.8 40.3 44.9 36.6",
                                   source == "All the measurements")
        side, ref, matters = "two-sided", None, 0.0
        if ui.checkbox("Compare with a reference value", value=not counts, key=f"ref_{counts}"):
            ref = ui.number_input("Reference percentage (%)" if counts else "Reference value", value=5.0 if counts else 42.0,
                                  format="%g", key=f"refv_{counts}")
            direction = ui.radio("What would concern you?", ["A true value on either side of the reference",
                                                            "Only a true value below it", "Only a true value above it"],
                                 index=0 if counts else 1, key=f"direction_{counts}",
                                 help="For yield strength against a specified minimum, only lower values are a concern. Choose either "
                                      "side when a difference in both directions matters. Decide before seeing the data.")
            side = {"Only a true value below it": "upper", "Only a true value above it": "lower"}.get(direction, "two-sided")
            if not counts:
                matters = ui.number_input("Smallest difference that matters in practice (0 to skip)", value=0.0, min_value=0.0, format="%g")
    if data is None:
        return
    with right:
        if counts:
            x, n = data
            estimate, show = x / n, pct
            low, high = ss.exact_prop_interval(x, n, conf, side)
            ref = None if ref is None else ref / 100
            what = "percentage"
        else:
            estimate, sd, n, values = data
            show = fmt
            low, high = ss.mean_interval(estimate, sd, n, conf, side)
            what = "average"
        level = f"{conf * 100:g}%"
        if side == "upper":
            interval, words = f"≤ {show(high)}", f"at most {show(high)}"
        elif side == "lower":
            interval, words = f"≥ {show(low)}", f"at least {show(low)}"
        else:
            interval, words = f"{show(low)} to {show(high)}", f"between {show(low)} and {show(high)}"
        if ref is None:
            ui.answer(f"The true {what} is likely {words}", f"This is the {level} confidence interval. Your sample {what} is {show(estimate)}.", "success")
        elif low <= ref <= high:
            ui.answer(f"{show(ref)} is consistent with your sample",
                      f"Your sample {what} is {show(estimate)}, but at {level} confidence the true {what} could be {words}. "
                      f"That includes {show(ref)}, so you can't rule it out. This doesn't prove the true value is {show(ref)}.", "success")
        elif matters and abs(estimate - ref) < matters:
            ui.answer(f"Different from {show(ref)}, but by less than you said matters",
                      f"The interval ({words}) excludes {show(ref)}, but the difference of {show(abs(estimate - ref))} is smaller than {show(matters)}.", "warning")
        else:
            ui.answer(f"{show(ref)} is not consistent with your sample",
                      f"At {level} confidence the true {what} is {words}, which excludes {show(ref)}.", "danger")
        a, b = st.columns(2)
        with a:
            ui.result_card(f"{level} confidence " + ("interval" if side == "two-sided" else "bound (one-sided)"), interval)
            if side != "two-sided":
                both = (ss.exact_prop_interval(x, n, conf) if counts else ss.mean_interval(estimate, sd, n, conf))
                ui.result_card(f"{level} confidence interval (two-sided)", f"{show(both[0])} to {show(both[1])}",
                               description="Shows the precision in both directions. The answer above uses the one-sided bound.")
        with b:
            ui.result_card(f"Sample {what}", show(estimate), description=f"From {n:,} samples.")
        if counts:
            if x == 0 and side == "two-sided":
                ui.caution("You found none. To show the rate is below a limit, use “How many clean samples do I need?”, which uses the one-sided bound.")
            ui.notes("Exact (Clopper-Pearson) binomial interval. Its true confidence is never less than stated.",
                     ["Samples are random and independent.", "The population is at least 10 times larger than the sample."])
        else:
            if sd == 0:
                ui.caution("The standard deviation is 0, so the interval has no width. Check whether the readings were rounded.")
            data_cautions("Sample", n, values)
            if ref is not None and matters and low <= ref <= high and max(
                    ref - low if math.isfinite(low) else 0, high - ref if math.isfinite(high) else 0) > matters:
                ui.caution(f"The interval also includes values more than {fmt(matters)} from the reference. More measurements would narrow it.")
            ui.notes("Mean ± t × SD / √n (Equation 2 in the paper), with n − 1 degrees of freedom. A one-sided bound puts all the error on one side.",
                     ["Measurements are independent and roughly normal, or there are enough of them for the average to be.",
                      "The interval describes the true average, not the range of individual measurements.",
                      "The confidence level describes how often this method captures the true value over many samples."])


# --- 4. Clean samples -------------------------------------------------------
def clean_samples():
    left, right = page("How many clean samples do I need?",
                       "Show that a problem, such as inconsistent pipe, is rare. The starting values are the paper's 59-dig example.")
    with left:
        limit = ui.number_input("Highest rate you could accept (%)", value=5.0, min_value=0.1, max_value=99.0, step=1.0) / 100
        conf = confidence_input()
        allowed = int(ui.number_input("Number you are prepared to find", value=0, min_value=0, max_value=50, step=1,
                                      help="Set this before sampling. Each one allowed increases the sample size."))
        population = int(ui.number_input("Population size (0 if large or unknown)", value=0, min_value=0, max_value=20000, step=1,
                                         help="Number of possible locations or items. Leave 0 if it is at least 10 times your sample.")) or None
    n = ss.n_acceptance(limit, conf, allowed, population)
    with right:
        if n is None:
            ui.answer("Sampling can't show this", "With this population size and number allowed, no sample can demonstrate the limit. "
                      "Allow fewer finds, or raise the acceptable rate.", "danger")
        else:
            find = "none of them have the problem" if allowed == 0 else f"no more than {allowed} of them {'has' if allowed == 1 else 'have'} the problem"
            ui.answer(f"Take {n:,} samples", f"If {find}, you can say with {conf * 100:g}% confidence that the rate is {limit * 100:g}% or less. "
                      "It doesn't show that the problem is absent everywhere else.", "success")
            if allowed == 0 and population is None:
                if abs(conf - 0.95) < 1e-9:
                    ui.result_card("Rule of 3 check", f"{math.ceil(3 / limit - 1e-9):,}", unit="samples",
                                   description="Quick approximation: 3 divided by the rate. It only applies at 95% confidence with none found.")
                sizes = np.unique(np.linspace(1, max(n * 1.4, 10), 80).astype(int))
                line_chart(sizes, 1 - (1 - limit) ** sizes, f"Chance of finding at least one if the true rate is {limit * 100:g}%",
                           "Number of samples", "Chance", target=conf, mark=(n, 1 - (1 - limit) ** n, f"{n:,} samples"))
        st.subheader("What have I shown so far?")
        a, b = st.columns(2)
        with a:
            done = int(ui.number_input("Samples taken so far", value=20, min_value=1, step=1))
        with b:
            found = int(ui.number_input("Number found so far", value=0, min_value=0, step=1))
        if found > done:
            st.error("The number found can't be larger than the number taken.")
        else:
            upper = ss.exact_prop_interval(found, done, conf, "upper")[1]
            ui.result_card(f"{conf * 100:g}% confidence the rate is no more than", pct(upper),
                           description=f"Based on {found} found in {done:,} samples" + (", without the population size." if population else "."),
                           variant="success" if upper <= limit + 1e-12 else "warning")
        if found > allowed:
            ui.caution("You have found more than the plan allows. Extending the sample until it passes isn't valid at the stated confidence. "
                       "Follow the next steps in your plan, such as reviewing how the population is defined.")
        ui.notes("Exact binomial calculation: the smallest n where the chance of finding no more than the allowed number is at most "
                 "1 − confidence. With a population size it uses the hypergeometric distribution.",
                 ["Locations are chosen at random from one population. Digs chosen for other reasons, such as anomalies, may not represent it.",
                  "Each sample is correctly classified.", "The sample size and the number allowed are set before sampling starts."])


# --- 5. Bayesian updating ---------------------------------------------------
def bayesian():
    left, right = page("How sure am I after each test?",
                       "Start from what you believe, then update it with each result. The starting values are the paper's examples.")
    with left:
        mode = ui.radio("What are you testing?", ["One claim, tested repeatedly", "How common a problem is"],
                        help="One claim: for example, yield strength is at least 42 ksi. How common: for example, the share of inconsistent pipe.")
    (_sequential if mode.startswith("One") else _beta)(left, right)


def _sequential(left, right):
    with left:
        prior = ui.number_input("Belief that the claim is true before testing (%)", value=10.0, min_value=0.1, max_value=99.0) / 100
        hit = ui.number_input("Chance a test passes if the claim is true (%)", value=60.0, min_value=0.1, max_value=99.9) / 100
        false = ui.number_input("Chance a test passes if the claim is false (%)", value=40.0, min_value=0.1, max_value=99.9,
                                help="The paper uses 100% minus the figure above. Use your tool's qualification data if you have it.") / 100
        target = ui.number_input("Belief you need to reach (%)", value=95.0, min_value=50.0, max_value=99.9) / 100
        passes = int(ui.number_input("Tests passed so far", value=0, min_value=0, max_value=10000, step=1))
        fails = int(ui.number_input("Tests failed so far", value=0, min_value=0, max_value=10000, step=1))
    now = ss.sequential_posterior(prior, hit, false, passes, fails)
    total = ss.passes_needed(prior, hit, false, target, fails)
    with right:
        if hit <= false:
            ui.answer("These tests can't support the claim", "A pass is no more likely when the claim is true than when it is false, "
                      "so passing tests don't add evidence.", "danger")
            return
        if now >= target - 1e-12:
            ui.answer(f"You have reached {pct(now)}", f"That meets your {target * 100:g}% target.", "success")
        elif total is None:
            ui.answer("The target is out of reach", "It would take more than 100,000 passing tests.", "danger")
        else:
            more = total - passes
            ui.answer(f"{more:,} more passing test{'s' if more != 1 else ''} needed",
                      f"Your belief is now {pct(now)}. With no {'more ' if fails else ''}failures it reaches {target * 100:g}% after {total:,} passes in total.", "default")
        end = max(total or 0, passes, 5) + 2
        ks = np.unique(np.linspace(0, end, min(end + 1, 80)).astype(int))
        mark = (total, ss.sequential_posterior(prior, hit, false, total, fails), f"{total:,} passes") if total else None
        line_chart(ks, [ss.sequential_posterior(prior, hit, false, int(k), fails) for k in ks],
                   "Belief that the claim is true", "Passing tests", "Belief", target=target, mark=mark)
        st.subheader("How much does the starting belief matter?")
        rows = [{"Starting belief": pct(p, 1), "Total passing tests needed": ss.passes_needed(p, hit, false, target, fails)}
                for p in sorted({0.05, 0.1, 0.2, 0.3, 0.5, prior})]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.session_state.report["tables"].append(("Effect of the starting belief", pd.DataFrame(rows)))
        if prior > 0.3:
            ui.caution("A starting belief above 30% needs documented evidence, such as manufacturing or operating records.")
        ui.caution("Each test is treated as independent. If your tool has a consistent bias, or you repeat readings on the same pipe, "
                   "the tests share errors and give less evidence than shown here.")
        ui.notes("Bayes' Theorem applied after each test (Equations 8 to 11 in the paper). Each result becomes the starting point for the next.",
                 ["The claim is either true or false for the whole population, so the population is uniform.",
                  "Test errors are independent.", "The starting belief, target and stopping rule are set before testing."])


def _beta(left, right):
    with left:
        limit = ui.number_input("Highest rate you could accept (%)", value=5.0, min_value=0.1, max_value=99.0) / 100
        target = ui.number_input("Certainty you need (%)", value=95.0, min_value=50.0, max_value=99.9) / 100
        n = int(ui.number_input("Samples taken so far", value=10, min_value=0, step=1, key="beta_n"))
        x = int(ui.number_input("Number found so far", value=0, min_value=0, step=1, key="beta_x"))
        a = ui.number_input("Prior α", value=0.5, min_value=0.01, help="0.5 and 0.5 is the neutral prior the paper suggests.")
        b = ui.number_input("Prior β", value=0.5, min_value=0.01)
    if x > n:
        left.error("The number found can't be larger than the number taken.")
        return
    above = ss.beta_prob_above(limit, a, b, x, n)
    with right:
        try:
            more = ss.clean_samples_needed(limit, a, b, x, n, target)
        except ValueError:
            st.error("This would take more than 10 million samples.")
            return
        if more == 0:
            ui.answer(f"You are {pct(1 - above)} sure the rate is {limit * 100:g}% or less", f"That meets your {target * 100:g}% target.", "success")
        else:
            ui.answer(f"{more:,} more clean sample{'s' if more != 1 else ''} needed",
                      f"There is still a {pct(above)} chance that the rate is above {limit * 100:g}%. "
                      f"With nothing else found, you reach {target * 100:g}% certainty at {n + more:,} samples in total.", "default")
        ui.result_card(f"Chance the rate is above {limit * 100:g}%", pct(above), description=f"Updated distribution: Beta({a + x:g}, {b + n - x:g}).")
        end = max(more, 10)
        ks = np.unique(np.linspace(0, end * 1.2, 80).astype(int))
        line_chart(n + ks, [1 - ss.beta_prob_above(limit, a, b, x, n + int(k)) for k in ks],
                   f"Certainty that the rate is {limit * 100:g}% or less, if nothing more is found", "Total samples", "Certainty", target=target,
                   mark=(n + more, 1 - ss.beta_prob_above(limit, a, b, x, n + more), f"{n + more:,} samples") if more else None)
        rows = [{"Prior": name, "Total samples needed": n + ss.clean_samples_needed(limit, pa, pb, x, n, target)}
                for name, pa, pb in [("Neutral: Beta(0.5, 0.5)", .5, .5), ("Uniform: Beta(1, 1)", 1, 1), (f"Yours: Beta({a:g}, {b:g})", a, b)]]
        rows.append({"Prior": "No prior (page “How many clean samples do I need?”)",
                     "Total samples needed": ss.n_acceptance(limit, target, x)})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.session_state.report["tables"].append(("Effect of the prior", pd.DataFrame(rows)))
        if a / (a + b) < 0.1 and a + b > 2:
            ui.caution("Your prior already assumes the problem is rare. Document the evidence for it.")
        ui.notes("Beta-binomial updating: a Beta(α, β) prior becomes Beta(α + found, β + clean).",
                 ["Locations are chosen at random from one population.", "The prior is chosen before sampling and can be justified."])


PAGES = {
    "How many samples do I need?": sample_size,
    "Could my two samples come from the same population?": two_samples,
    "What is the confidence interval for my sample?": confidence,
    "How many clean samples do I need?": clean_samples,
    "How sure am I after each test?": bayesian,
}
