"""The individual statistical tools. Both apps draw them, through toolkit.py."""
import numpy as np
import scipy.stats as stats

import sampling_stats as ss
import toolkit as ui
from charts import MARK, Chart, Series

LINE = "#6366f1"
CURVE, SOFT, SHADE = "#E2502A", "#F8BFAB", "#FBDDD2"  # distribution plots


def verdict(significant, p, alpha, meaning):
    """The conclusion of a hypothesis test."""
    p_text = "p < 0.0001" if p < 0.0001 else f"p = {p:.4f}"
    ui.answer("Reject H₀" if significant else "Fail to reject H₀",
              f"{p_text}, {'below' if significant else 'not below'} α = {alpha:g}. {meaning}" + ("" if significant else " This does not prove H₀."),
              "danger" if significant else "success")


def t_test():
    col1, col2 = ui.page("T-Test Calculation", "Determine if group means differ significantly.")
    with col1:
        mode = ui.radio("Test Type", ["One-Sample", "Two-Sample"])
        tail = ui.radio("Tails", ["Two-Tailed", "One-Tailed"])
        tailDir = "greater"
        if tail == "One-Tailed":
            tailDir = ui.selectbox("Direction", ["Greater Than (μ₁ > μ₂)", "Less Than (μ₁ < μ₂)"])
            tailDir = "greater" if "Greater" in tailDir else "less"

        alpha = ui.number_input("Alpha (α)", value=0.05, min_value=0.001, max_value=0.5, step=0.01)

        ui.heading("Sample 1")
        m1 = ui.number_input("Mean (Sample 1)", value=105.0)
        sd1 = ui.number_input("Std Dev (Sample 1)", value=15.0, min_value=0.001)
        n1 = ui.number_input("n (Sample 1)", value=30, min_value=2, step=1)

        if mode == "One-Sample":
            ui.heading("Target Population")
            m2 = ui.number_input("Population Mean (μ₀)", value=100.0)
            sd2, n2 = 0, 0
        else:
            ui.heading("Sample 2")
            m2 = ui.number_input("Mean (Sample 2)", value=100.0)
            sd2 = ui.number_input("Std Dev (Sample 2)", value=15.0, min_value=0.001)
            n2 = ui.number_input("n (Sample 2)", value=30, min_value=2, step=1)

    # Executing computational backend
    if mode == "One-Sample":
        df = max(n1 - 1, 1)
        t_stat = (m1 - m2) / (sd1 / np.sqrt(n1))
        hyp_label = "H₁: μ₁ ≠ μ₀" if tail == "Two-Tailed" else ("H₁: μ₁ > μ₀" if tailDir == "greater" else "H₁: μ₁ < μ₀")
    else:
        v1 = (sd1 ** 2) / n1
        v2 = (sd2 ** 2) / n2
        df = ((v1 + v2) ** 2) / ((v1 ** 2) / (n1 - 1) + (v2 ** 2) / (n2 - 1))
        t_stat = (m1 - m2) / np.sqrt(v1 + v2)
        hyp_label = "H₁: μ₁ ≠ μ₂" if tail == "Two-Tailed" else ("H₁: μ₁ > μ₂" if tailDir == "greater" else "H₁: μ₁ < μ₂")

    p_two = 2 * stats.t.sf(np.abs(t_stat), df)
    p_greater = stats.t.sf(t_stat, df)
    p_less = stats.t.cdf(t_stat, df)
    p_val = p_two if tail == "Two-Tailed" else (p_greater if tailDir == "greater" else p_less)
    significant = p_val < alpha

    with col2:
        verdict(significant, p_val, alpha, "The difference is statistically significant." if significant else "The difference is not statistically significant.")
        x_axis = np.linspace(-4, 4, 200)
        series = [Series(x_axis, stats.t.pdf(x_axis, df), color=CURVE)]
        if -4 <= t_stat <= 4:
            series.append(Series([t_stat], [stats.t.pdf(t_stat, df)], "points", color=MARK))
        crit = stats.t.ppf(1 - alpha / (2 if tail == "Two-Tailed" else 1), df)
        bands = [(-4, -crit)] * (tail == "Two-Tailed" or tailDir == "less") + [(crit, 4)] * (tail == "Two-Tailed" or tailDir == "greater")
        ui.chart(Chart("Distribution Visualization", "t", "Density", series, bands=bands, vline=t_stat if -4 <= t_stat <= 4 else None, height=230))

        sub_col1, sub_col2 = ui.columns(2)
        with sub_col1:
            ui.result_card("T-Statistic", f"{t_stat:.3f}", description=hyp_label)
        with sub_col2:
            ui.result_card("P-Value", f"{p_val:.4f}", description="Two-tailed" if tail == "Two-Tailed" else f"One-tailed ({tailDir})")

        ui.result_card("Degrees of Freedom", f"{df:.1f}")

        ui.about("Understanding the T-Test", """
            <p>A T-test evaluates whether the difference between means is statistically significant or merely due to random chance.</p>
            <ul style="padding-left: 20px;">
                <li><strong>One-Sample:</strong> Compares your sample mean against a known target mean.</li>
                <li><strong>Two-Sample (Welch):</strong> Compares two independent groups without assuming equal variances.</li>
                <li><strong>Interpretation:</strong> A P-value smaller than Alpha (α) indicates that the probability of seeing this result by chance is low.</li>
            </ul>
            <p style="font-weight: bold; font-style: italic; color: #78350F; margin-top: 10px;">One-tailed vs Two-tailed:</p>
            <p>A <strong>two-tailed</strong> test asks "is there any difference?" — the rejection region is split equally across both tails. Use this when you have no prior expectation about direction, which is the safer default.</p>
            <p>A <strong>one-tailed</strong> test asks a directional question — "is μ₁ greater than μ₂?" or "is μ₁ less than μ₂?" — concentrating the entire rejection region in one tail. This gives more power to detect an effect in the predicted direction, but will miss an effect in the opposite direction entirely. Only choose a one-tailed test when the direction is justified by theory or prior evidence <em>before</em> seeing the data.</p>
        """)


def proportion_size():
    col1, col2 = ui.page("Sample Size for a Proportion", "Minimum sample to detect a true effect with specified power and confidence.")
    with col1:
        conf = ui.number_input("Confidence Level (1-α)", value=0.95, min_value=0.5, max_value=0.999)
        power = ui.number_input("Target Power (1-β)", value=0.80, min_value=0.5, max_value=0.999)
        error = ui.number_input("Detectable Difference (E)", value=0.05, min_value=0.001)
        p = ui.number_input("Estimated Rate (p)", value=0.50, min_value=0.001, max_value=0.999)
        pop = ui.number_input("Population (N)", value=0, min_value=0, step=1, help="Enter 0 for an infinite / very large population.")

    z_alpha = np.abs(stats.norm.ppf((1 - conf) / 2))
    z_beta = np.abs(stats.norm.ppf(power))
    n0 = ((z_alpha + z_beta) ** 2 * p * (1 - p)) / (error ** 2)
    n_result = int(np.ceil(n0 / (1 + (n0 - 1) / pop))) if pop > 0 else int(np.ceil(n0))

    with col2:
        ui.answer(f"n = {n_result:,}", "Minimum number of samples needed to detect the specified difference with the given confidence and power.")
        ui.about("Strategic Design", """
            <p>This calculation considers both Type I error (Confidence) and Type II error (Power) to ensure your study is not "underpowered."</p>
            <p>If the population is at least 10 times larger than the sample size, you can use the infinite population formula.</p>
            <p>The detectable difference has a direct impact on the required sample size. A smaller detectable difference requires a much larger sample size.</p>
        """)


def oc_curves():
    col1, col2 = ui.page("OC Curves", "Probability of lot acceptance versus defect rate.")
    with col1:
        n = ui.number_input("Sample Size (n)", value=50, min_value=1, step=1)
        c = ui.number_input("Acceptance Number (c)", value=2, min_value=0, step=1)
        maxDefect = ui.number_input("LTPD / RQL", value=0.08, min_value=0.0, max_value=1.0)

        beta_risk = stats.binom.cdf(c, n, maxDefect)
        ui.answer(f"Consumer's risk (β) = {beta_risk * 100:.2f}%", f"Probability of accepting a lot with a {maxDefect * 100:.1f}% defect rate (the LTPD).")

    with col2:
        p_vals = np.linspace(0, 0.25, 100)
        ui.chart(Chart("Acceptance Probability P(a) vs Defect Rate (p)", "Defect rate (p)", "P(accept)",
                       [Series(p_vals, stats.binom.cdf(c, n, p_vals), color=LINE, width=3),
                        Series([maxDefect], [beta_risk], "points", color="#f43f5e", size=10)], height=260))

        ui.about("Operating Characteristics", """
            <p>The OC curve shows how well a sampling plan (n, c) discriminates between good and bad lots.</p>
            <p>The <strong>Consumer's Risk (β)</strong> is the probability of accepting a lot that has a defect rate equal to the LTPD.</p>
        """)


def confidence_intervals():
    col1, col2 = ui.page("Confidence Intervals", "Range likely to contain the true population mean.")
    with col1:
        mean = ui.number_input("Mean", value=100.0)
        sd = ui.number_input("Std Dev", value=15.0, min_value=0.001)
        n = ui.number_input("n", value=30, min_value=2, step=1)
        conf = ui.number_input("Confidence Level", value=0.95, min_value=0.01, max_value=0.999)

    moe = ss.mean_interval(0.0, sd, n, conf)[1]

    with col2:
        ui.answer(f"{conf * 100:g}% confidence interval: {mean - moe:.2f} to {mean + moe:.2f}", f"For the population mean, from a sample of n = {n:,}.")
        ui.result_card("Margin of Error", f"{moe:.3f}", description="Half-width of the confidence interval.")

        k = ss.tolerance_k(n, 0.95, conf)
        ui.insight_box("What a confidence interval is and is not", f"""
            <p><strong>It is</strong> a measure of the uncertainty in the estimated <strong>mean</strong>: a range of plausible values for the population mean, given this sample.</p>
            <p><strong>It is not</strong> a measure of the population. It does not mean that {conf * 100:g}% of individual values lie within the interval.
            It narrows toward zero width as n increases, while the variation in the population stays the same.</p>
            <p><strong>With these inputs, at {conf * 100:g}% confidence:</strong></p>
            <ul style="padding-left: 20px;">
                <li>The mean is estimated to lie within <strong>{mean - moe:.2f} to {mean + moe:.2f}</strong> (confidence interval).</li>
                <li>At least 95% of individual values are estimated to lie within <strong>{mean - k * sd:.2f} to {mean + k * sd:.2f}</strong> (tolerance interval, for a normal population).</li>
            </ul>
            <p>To describe individual values, use <strong>Tolerance Intervals</strong>.</p>
        """)
        ui.about("Interpreting the Confidence Level", """
            <p>The margin of error decreases as your sample size (n) increases, reflecting greater precision in your estimate.</p>
            <p><strong>Correct interpretation:</strong> If you repeated this study many times and constructed a 95% CI each time, approximately 95% of those intervals would contain the true population mean. The confidence refers to the <em>procedure</em>, not to any single interval.</p>
            <p>A 95% CI does <strong>not</strong> mean "there is a 95% probability that the true mean lies within this interval." The true population mean is a fixed (unknown) value — it either is or isn't inside this particular interval. Probability statements about the true mean belong to Bayesian credible intervals, not frequentist confidence intervals.</p>
        """)


def power_analysis():
    col1, col2 = ui.page("Power Analysis", "Probability of detecting a true difference.")
    with col1:
        mode = ui.radio("Test Type", ["One-Sample", "Two-Sample"])
        p1 = ui.number_input("p1", value=0.50, min_value=0.0, max_value=1.0)
        p2 = ui.number_input("p2", value=0.55, min_value=0.0, max_value=1.0)
        n = ui.number_input("n", value=100, min_value=1, step=1)
        alpha = ui.number_input("Alpha", value=0.05, min_value=0.001, max_value=0.5)

    h = np.abs(2 * np.arcsin(np.sqrt(p1)) - 2 * np.arcsin(np.sqrt(p2)))
    factor = np.sqrt(n / 2) if mode == "Two-Sample" else np.sqrt(n)
    current_power = stats.norm.cdf((h * factor) - np.abs(stats.norm.ppf(alpha / 2)))

    with col2:
        ui.answer(f"Power = {current_power:.3f}", "Adequately powered (at least 0.80)." if current_power >= 0.8 else "Underpowered (below 0.80). Consider increasing the sample size.")
        ui.result_card("Effect Size (Cohen h)", f"{h:.4f}", description="Arcsine-transformed difference between proportions.")
        ui.about("Power and Effect Size", """
            <p>Statistical power is the probability that the test correctly rejects the null hypothesis when the alternative hypothesis is true.</p>
            <p>Power increases with sample size (n) and effect size.</p>
            <p style="font-weight: bold; font-style: italic; color: #78350F; margin-top: 10px;">Caution — the risks of underpowered studies:</p>
            <p>When power is too low (typically below 0.80), several serious problems arise. First, a non-significant result cannot be interpreted as evidence that no difference exists — it may simply mean the study was too small to detect it. Second, underpowered studies that do find a significant result tend to <strong>overestimate effect sizes</strong>, a phenomenon known as the "Winner's Curse," because only the largest random fluctuations cross the significance threshold. Third, findings from underpowered studies have low reproducibility. Always determine your required sample size <em>before</em> collecting data, not after.</p>
        """)


def binomial_interval():
    col1, col2 = ui.page("Binomial Confidence Interval", "Confidence interval for a proportion.")
    with col1:
        x = ui.number_input("Successes (x)", value=15, min_value=0, step=1)
        n = ui.number_input("Trials (n)", value=100, min_value=1, step=1)
        conf = ui.number_input("Confidence Level", value=0.95, min_value=0.01, max_value=0.999)

        method = ui.selectbox("Method", ["Exact (Clopper-Pearson)", "Wilson score"])
        if x > n:
            ui.error("Successes can't be larger than trials.")
            return

    p = x / n
    low, high = (ss.exact_prop_interval if method.startswith("Exact") else ss.wilson_interval)(x, n, conf)

    with col2:
        ui.answer(f"{conf * 100:g}% confidence interval: {low * 100:.1f}% to {high * 100:.1f}%", f"For the population proportion, from {x:,} successes in {n:,} trials.")
        ui.result_card("Observed Proportion", f"{p*100:.1f}", unit="%", description="x / n")
        ui.about("Choosing a Method", """
            <p><strong>Exact (Clopper-Pearson)</strong> never covers less than the stated confidence, so it is the conservative choice. It is wider than it needs to be for small samples.</p>
            <p><strong>Wilson score</strong> is narrower, and its coverage is close to the stated confidence on average. It can fall slightly below it.</p>
            <p>The simpler Wald interval (p ± z√(p(1−p)/n)) isn't offered, because its coverage is poor when <em>n</em> is small or the proportion is near 0 or 1.</p>
        """)


def bayesian_binomial():
    col1, col2 = ui.page("Bayesian Credible Intervals", "Update Beta prior with observed data.")
    with col1:
        priorA = ui.number_input("Prior α", value=0.5, min_value=0.001)
        priorB = ui.number_input("Prior β", value=0.5, min_value=0.001)
        x = ui.number_input("Observed Successes (x)", value=15, min_value=0, step=1)
        n = ui.number_input("Total Trials (n)", value=100, min_value=1, step=1)

        if x > n:
            ui.error("Successes can't be larger than trials.")
            return

    postA = priorA + x
    postB = priorB + (n - x)
    lo = stats.beta.ppf(0.025, postA, postB)
    hi = stats.beta.ppf(0.975, postA, postB)
    postMean = postA / (postA + postB)

    with col2:
        ui.answer(f"95% credible interval: {lo * 100:.2f}% to {hi * 100:.2f}%", f"For the true proportion, after updating the prior with {x} successes from {n} trials.")
        x_axis = np.linspace(0, 1, 200)
        ui.chart(Chart("Prior vs Posterior Distribution", "Proportion", "Density",
                       [Series(x_axis, stats.beta.pdf(x_axis, priorA, priorB), color="#94a3b8", dashed=True, name="Prior"),
                        Series(x_axis, stats.beta.pdf(x_axis, postA, postB), color=CURVE, width=3.5, name="Posterior")], height=240, legend=True))

        ui.result_card("Posterior alpha", f"{postA:.2f}", description=f"Prior alpha + successes: {priorA} + {x}")
        ui.result_card("Posterior beta", f"{postB:.2f}", description=f"Prior beta + failures: {priorB} + {n - x}")

        ui.result_card("Posterior Mean", f"{postMean*100:.2f}", unit="%", description=f"Best single-point estimate of the true proportion after updating the prior (alpha={priorA}, beta={priorB}) with {x} successes from {n} trials.")

        ui.about("Bayesian Learning", """
            <p>Bayesian inference combines existing knowledge (the Prior) with new observed evidence to produce an updated belief — the Posterior distribution.</p>
            <p style="font-weight: bold; font-style: italic; color: #78350F; margin-top: 10px;">Variable explanations:</p>
            <ul style="padding-left: 20px;">
                <li><strong>Prior α:</strong> Encodes prior belief in successes. Interpreted as pseudo-counts of successes seen before this study. Setting α=1 alongside β=1 gives a flat, uninformative prior. Setting α=0.5 and β=0.5 gives a U-shaped prior. α and β can be any positive real numbers.</li>
                <li><strong>Prior β:</strong> Encodes prior belief in failures. Analogous to α but for failures. Larger values shift the prior toward lower proportions.</li>
                <li><strong>x (Successes):</strong> The number of positive outcomes observed in your new data. This updates the prior: the Posterior α becomes α + x.</li>
                <li><strong>n (Trials):</strong> Total number of trials in your new data. The Posterior β becomes β + (n − x). More trials pull the posterior sharply toward the observed rate.</li>
            </ul>
            <p>The posterior distribution is Beta(α + x, β + n − x). As n grows, the data overwhelms the prior and the posterior narrows around the true proportion.</p>
        """)


def bayes_theorem():
    col1, col2 = ui.page("Bayes' Theorem", "Posterior probability calculation.")
    with col1:
        prior = ui.number_input("Prior P(A)", value=0.01, min_value=0.0, max_value=1.0)
        sens = ui.number_input("Sensitivity P(B|A)", value=0.95, min_value=0.0, max_value=1.0)
        fpr = ui.number_input("False Positive Rate P(B|¬A)", value=0.05, min_value=0.0, max_value=1.0)

        if sens * prior + fpr * (1 - prior) == 0:
            ui.error("With these values a positive result can never happen, so there is nothing to update.")
            return

    post = (sens * prior) / ((sens * prior) + (fpr * (1 - prior)))

    with col2:
        ui.answer(f"P(A|B) = {post * 100:.2f}%", "Posterior probability that the condition is present given a positive test result.")
        ui.about("The Base Rate Fallacy", """
            <p>Bayes' Theorem shows how even a very accurate test can have a low posterior probability if the prior probability (base rate) is extremely low.</p>
            <p style="font-weight: bold; font-style: italic; color: #78350F; margin-top: 10px;">Variable explanations:</p>
            <ul style="padding-left: 20px;">
                <li><strong>Prior P(A):</strong> Your baseline belief that the condition is present before any test is run — e.g., the prevalence of a disease in the population. The complement is P(¬A) = 1 - P(A).</li>
                <li><strong>Sensitivity P(B|A):</strong> The probability that the test returns a positive result given that the condition is truly present. A value of 0.95 means the test correctly identifies 95% of true cases.</li>
                <li><strong>False Positive Rate P(B|¬A):</strong> The probability that the test returns a positive result when the condition is actually absent. A value of 0.05 means 5% of healthy subjects will incorrectly test positive.</li>
            </ul>
        """)


def tolerance_intervals():
    col1, col2 = ui.page("Tolerance Intervals", "Bounds for population proportion.")
    with col1:
        mean = ui.number_input("Mean", value=10.0)
        sd = ui.number_input("Std Dev", value=0.5, min_value=0.001)
        confLevel = ui.number_input("Confidence Level (1-α)", value=0.95, min_value=0.01, max_value=0.999)
        popProp = ui.number_input("Population Proportion (p)", value=0.99, min_value=0.01, max_value=0.999)
        n = ui.number_input("Sample Size (n)", value=50, min_value=2, step=1)

    k = ss.tolerance_k(n, popProp, confLevel)

    with col2:
        ui.answer(f"Tolerance interval: {mean - k * sd:.3f} to {mean + k * sd:.3f}", f"We are {confLevel * 100:g}% confident that at least {popProp * 100:g}% of all individual units fall between these limits.")
        ui.result_card("Tolerance Factor k", f"{k:.4f}", description=f"k-factor for a {popProp * 100:g}%/{confLevel * 100:g}% two-sided tolerance interval (n = {n}).")

        low, high = ss.mean_interval(mean, sd, n, confLevel)
        ui.insight_box("What a tolerance interval is and is not", f"""
            <p><strong>It is</strong> a measure of the <strong>population</strong>: a range estimated to contain at least a stated proportion of individual values.
            It allows for both the variation between individual values and the uncertainty in the sample mean and standard deviation.</p>
            <p><strong>It is not</strong> a confidence interval. A confidence interval describes only the uncertainty in the mean and says nothing about where individual values lie.
            It is also not a range that contains every value: up to {(1 - popProp) * 100:.3g}% may lie outside.</p>
            <p><strong>With these inputs, at {confLevel * 100:g}% confidence:</strong></p>
            <ul style="padding-left: 20px;">
                <li>At least {popProp * 100:g}% of individual values are estimated to lie within <strong>{mean - k * sd:.3f} to {mean + k * sd:.3f}</strong> (tolerance interval).</li>
                <li>The mean is estimated to lie within <strong>{low:.3f} to {high:.3f}</strong> (confidence interval).</li>
            </ul>
            <p>It assumes a normally distributed population. Departures from normality matter most when the proportion is high.</p>
        """)
        ui.about("The Two Percentages", f"""
            <p><strong>Population proportion ({popProp * 100:g}%)</strong> is the share of individual values the interval is meant to contain.</p>
            <p><strong>Confidence level ({confLevel * 100:g}%)</strong> describes the method. If sampling were repeated many times, about {confLevel * 100:g}% of the intervals calculated this way would contain at least {popProp * 100:g}% of the population.</p>
            <p><strong>Effect of sample size:</strong> as n increases, the interval approaches the range that holds the middle {popProp * 100:g}% of the population. It does not shrink toward zero as a confidence interval does.</p>
            <p>Tolerance intervals are useful in manufacturing and quality control, where the bulk of production must meet specification limits, not just the mean.</p>
        """)


def anova():
    ui.page("One-Way ANOVA", "Compare means across three or more independent groups.", split=False)
    groups = ui.table_input("Groups", ["Group", "Mean", "Std Dev", "n"],
                            [["Group 1", 12.5, 2.1, 20], ["Group 2", 14.8, 2.4, 20], ["Group 3", 13.2, 1.9, 20]], key="anova")
    alpha = ui.number_input("Alpha (α)", value=0.05, min_value=0.001, max_value=0.5)

    if len(groups) < 2:
        ui.info("Enter at least 2 complete groups.")
    else:
        k = len(groups)
        means, sds, ns = np.array([row[1:] for row in groups], dtype=float).T

        N = np.sum(ns)
        grandMean = np.sum(ns * means) / N
        ssBetween = np.sum(ns * (means - grandMean) ** 2)
        ssWithin = np.sum((ns - 1) * (sds ** 2))

        dfBetween = k - 1
        dfWithin = int(N - k)
        if ssWithin <= 0 or dfWithin < 1:
            ui.error("The groups need at least one standard deviation above 0 and more observations than groups.")
            return
        msBetween = ssBetween / dfBetween
        msWithin = ssWithin / dfWithin

        fStat = msBetween / msWithin
        pVal = stats.f.sf(fStat, dfBetween, dfWithin)
        etaSq = ssBetween / (ssBetween + ssWithin)
        significant = pVal < alpha

        verdict(significant, pVal, alpha, "At least one group mean differs from the others." if significant else "No significant difference between the group means.")
        col1, col2 = ui.columns(2)
        with col1:
            ui.result_table("ANOVA table", ["Source", "SS", "df", "MS", "F"],
                            [["Between", f"{ssBetween:.3f}", dfBetween, f"{msBetween:.3f}", f"{fStat:.3f}"],
                             ["Within", f"{ssWithin:.3f}", dfWithin, f"{msWithin:.3f}", "—"]], plain=True)

        with col2:
            sub1, sub2 = ui.columns(2)
            with sub1:
                ui.result_card("F-Statistic", f"{fStat:.3f}", description=f"df₁ = {dfBetween}, df₂ = {dfWithin}")
            with sub2:
                ui.result_card("P-Value", f"{pVal:.4f}", description=f"Significant at α = {alpha}" if significant else f"Not significant at α = {alpha}")
            ui.result_card("Effect Size η²", f"{etaSq:.3f}", description=f"{(etaSq * 100):.1f}% of total variance is explained by group membership. Small ≈ 0.01, Medium ≈ 0.06, Large ≈ 0.14.")

            ui.about("Understanding One-Way ANOVA", """
                <p>ANOVA tests whether the variance <em>between</em> group means is larger than what would be expected from the variance <em>within</em> groups by chance alone. The F-statistic is the ratio of these two variance estimates.</p>
                <p><strong>Assumptions:</strong> Groups are independent, observations within each group are approximately normally distributed, and group variances are roughly equal (homoscedasticity). ANOVA is robust to moderate violations of normality with larger samples.</p>
                <p><strong>Important limitation:</strong> A significant F-test only tells you that <em>at least one</em> group differs — it does not tell you <em>which</em> groups differ. Follow up with post-hoc tests (Tukey, Bonferroni) to identify specific pairwise differences.</p>
                <p><strong>η² (Eta-squared)</strong> is the effect size: the proportion of total variance explained by the grouping factor. It complements the p-value by describing the <em>magnitude</em> of the effect, not just its statistical significance.</p>
            """)


def chi_square():
    ui.page("Chi-Square Test", "Test for goodness of fit or independence between categorical variables.", split=False)
    mode = ui.radio("Test Type", ["Goodness of Fit", "Independence"])
    alpha = ui.number_input("Alpha (α)", value=0.05, min_value=0.001, max_value=0.5)

    if mode == "Goodness of Fit":
        counts = ui.table_input("Counts", ["Category", "Observed", "Expected"],
                                [["Category A", 30, 25], ["Category B", 20, 25], ["Category C", 28, 25], ["Category D", 22, 25]], key="gof")
        obs = np.array([row[1] for row in counts], dtype=float)
        exp = np.array([row[2] for row in counts], dtype=float)

        if len(obs) < 2 or not np.all(exp > 0):
            ui.info("Enter at least 2 complete categories, with expected counts above 0.")
        elif not np.isclose(obs.sum(), exp.sum(), rtol=1e-6):
            ui.error(f"Observed counts add up to {obs.sum():g} but expected counts add up to {exp.sum():g}. They need the same total.")
        else:
            chi2, p_val = stats.chisquare(f_obs=obs, f_exp=exp)
            df = len(obs) - 1
            significant = p_val < alpha
            verdict(significant, p_val, alpha, "The observed distribution differs from the expected distribution." if significant else "No significant departure from the expected distribution.")

            col1, col2 = ui.columns(2)
            with col1:
                ui.result_card("χ² Statistic", f"{chi2:.3f}", description=f"Degrees of freedom: {df}")
            with col2:
                ui.result_card("P-Value", f"{p_val:.4f}", description=f"Significant at α = {alpha}" if significant else f"Not significant at α = {alpha}")

    else:
        counts = ui.table_input("Counts", ["Col A", "Col B"], [[40, 20], [15, 35]], key="indep", row_names=["Row A", "Row B"])
        matrix = np.array(counts, dtype=float)
        if len(matrix) < 2:
            ui.info("Enter at least 2 complete rows.")
        elif np.any(matrix < 0) or np.any(matrix.sum(axis=0) == 0) or np.any(matrix.sum(axis=1) == 0):
            ui.error("Counts can't be negative, and every row and column needs a total above 0.")
        else:
            chi2, p_val, df, expected_matrix = stats.chi2_contingency(matrix)
            n_total = np.sum(matrix)
            min_dim = min(matrix.shape) - 1
            cramers_v = np.sqrt(chi2 / (n_total * min_dim)) if n_total > 0 and min_dim > 0 else 0
            significant = p_val < alpha
            verdict(significant, p_val, alpha, "The two variables are associated." if significant else "No significant association between the two variables.")

            col1, col2 = ui.columns(2)
            with col1:
                ui.result_card("χ² Statistic", f"{chi2:.3f}", description=f"Degrees of freedom: {df}")
                ui.result_card("Cramér's V", f"{cramers_v:.3f}", description="Effect size: 0–0.1 negligible, 0.1–0.3 small, 0.3–0.5 moderate, 0.5+ strong.")
            with col2:
                ui.result_card("P-Value", f"{p_val:.4f}", description=f"Significant at α = {alpha}" if significant else f"Not significant at α = {alpha}")

    ui.about("Understanding Chi-Square Tests", """
        <p>The chi-square test compares <em>observed</em> counts to <em>expected</em> counts. A large χ² statistic means the observed data deviate substantially from what the null hypothesis predicts.</p>
        <p><strong>Goodness of Fit</strong> tests whether a single categorical variable follows a specified theoretical distribution (e.g., are defects equally spread across shift times?).</p>
        <p><strong>Test of Independence</strong> tests whether two categorical variables are associated with each other (e.g., is defect type related to production line?). Expected counts are computed from the marginal totals.</p>
        <p><strong>Key assumption:</strong> Expected counts in each cell should be ≥ 5. If this is violated, consider Fisher's Exact Test or combining sparse categories.</p>
        <p><strong>Cramér's V</strong> measures association strength independently of sample size — a large sample can produce a significant p-value from a negligibly small true effect.</p>
    """)


def poisson():
    col1, col2 = ui.page("Poisson Distribution", "Probability of event counts over a fixed interval.")
    with col1:
        lam = ui.number_input("Rate λ (lambda)", value=4.0, min_value=0.001)
        k = ui.number_input("k (number of events)", value=3, min_value=0, step=1)

        pmf = stats.poisson.pmf(k, lam)
        cdfLe = stats.poisson.cdf(k, lam)
        cdfLt = stats.poisson.cdf(k - 1, lam)
        cdfGe = 1 - cdfLt

        ui.answer(f"P(X = {int(k)}) = {pmf * 100:.3f}%", f"Probability of exactly {int(k)} events.")
        ui.result_card("P(X ≤ k)", f"{cdfLe*100:.3f}", unit="%", description=f"Probability of {int(k)} or fewer events.")
        ui.result_card("P(X < k)", f"{cdfLt*100:.3f}", unit="%", description=f"Probability of fewer than {int(k)} events.")
        ui.result_card("P(X ≥ k)", f"{cdfGe*100:.3f}", unit="%", description=f"Probability of {int(k)} or more events.")

    with col2:
        # A large rate has thousands of possible counts, so show the ones near the mean
        low, high = (0, max(20, int(np.ceil(lam * 3)))) if lam <= 50 else (int(max(0, lam - 6 * lam ** 0.5)), int(lam + 6 * lam ** 0.5))
        ks = np.unique(np.linspace(low, high, min(high - low + 1, 200)).astype(int))
        ui.chart(Chart("Probability Mass Function", "k Events", "Probability Mass",
                       [Series(ks, stats.poisson.pmf(ks, lam), "bar", color=[CURVE if i == k else SOFT for i in ks])], height=240))

        ui.about("Understanding the Poisson Distribution", """
            <p>The Poisson distribution models the number of times a rare event occurs within a fixed interval of time, space, or volume — given a known average rate λ and assuming events occur independently of one another.</p>
            <p><strong>Typical applications in sampling and quality:</strong> modelling defect counts per unit, non-conformances per batch, customer arrivals per hour, or errors per 1,000 lines of code.</p>
            <p><strong>Key properties:</strong> Both the mean and variance equal λ. When λ is large (≥ ~10), the Poisson approximates a normal distribution with mean λ and standard deviation √λ.</p>
            <p><strong>Relationship to binomial:</strong> When n is large and p is small (rare events), the Binomial(n, p) is well-approximated by Poisson(λ = np). This is useful when individual trial probabilities are hard to estimate but the average count is known.</p>
        """)


def normal():
    col1, col2 = ui.page("Normal Distribution", "Probabilities under the Gaussian bell curve.")
    with col1:
        mu = ui.number_input("Mean (μ)", value=0.0)
        sigma = ui.number_input("Std Dev (σ)", value=1.0, min_value=0.001)
        x = ui.number_input("x (value of interest)", value=1.0)

        z = (x - mu) / sigma
        ple = stats.norm.cdf(z)
        pge = 1 - ple
        pdf_val = stats.norm.pdf(x, mu, sigma)

        ui.answer(f"P(X ≤ {x:g}) = {ple * 100:.3f}%", f"Probability of a value at or below {x:g}.")
        ui.result_card("P(X > x)", f"{pge*100:.3f}", unit="%", description=f"Probability of a value above {x}.")
        ui.result_card("z-score", f"{z:.3f}", description=f"x is {abs(z):.2f} standard deviations { 'above' if x >= mu else 'below' } the mean.")
        ui.result_card("PDF f(x)", f"{pdf_val:.4f}", description="Probability density at exactly x (not a probability itself).")

    with col2:
        x_vals = np.linspace(mu - 4 * sigma, mu + 4 * sigma, 300)
        y_vals = stats.norm.pdf(x_vals, mu, sigma)
        series = [Series(x_vals, y_vals, color=CURVE, width=2.5)]
        below = x_vals <= x
        if below.any():
            shade_x, shade_y = x_vals[below], y_vals[below]
            series.insert(0, Series([shade_x[0], *shade_x, shade_x[-1]], [0, *shade_y, 0], "area", color=SHADE))
        ui.chart(Chart("Probability Density Function Area Shading", "x", "Density", series, height=240))

        ui.about("Understanding the Normal Distribution", """
            <p>The normal (Gaussian) distribution is the most widely used continuous distribution in statistics. It is fully described by its mean μ and standard deviation σ, and is symmetric around μ.</p>
            <p><strong>The 68–95–99.7 rule:</strong> approximately 68% of values fall within ±1σ of the mean, 95% within ±2σ, and 99.7% within ±3σ.</p>
            <p><strong>Sampling relevance:</strong> By the Central Limit Theorem, the mean of a large sample from almost any distribution is approximately normally distributed — the foundation of confidence intervals and t-tests.</p>
            <p><strong>z-score:</strong> The standardised value z = (x − μ) / σ measures how many standard deviations x lies from the mean, enabling comparison across different scales.</p>
        """)


def binomial():
    col1, col2 = ui.page("Binomial Distribution", "Probability of k successes in n independent trials.")
    with col1:
        n = ui.number_input("Trials (n)", value=20, min_value=1, max_value=100, step=1)
        p = ui.number_input("Success probability (p)", value=0.30, min_value=0.0, max_value=1.0)
        k = ui.number_input("k (successes of interest)", value=5, min_value=0, max_value=int(n), step=1)

        pmf = stats.binom.pmf(k, n, p)
        cdfLe = stats.binom.cdf(k, n, p)
        cdfLt = stats.binom.cdf(k - 1, n, p) if k > 0 else 0
        cdfGe = 1 - cdfLt
        mean = n * p
        sd = np.sqrt(n * p * (1 - p))

        ui.answer(f"P(X = {int(k)}) = {pmf * 100:.3f}%", f"Probability of exactly {int(k)} successes.")
        ui.result_card("P(X ≤ k)", f"{cdfLe*100:.3f}", unit="%", description=f"Probability of {int(k)} or fewer successes.")
        ui.result_card("P(X ≥ k)", f"{cdfGe*100:.3f}", unit="%", description=f"Probability of {int(k)} or more successes.")
        ui.result_card("Mean / Std Dev", f"{mean:.2f} / {sd:.2f}", description=f"Expected successes np = {mean:.2f}. Spread √(np(1−p)) = {sd:.2f}.")

    with col2:
        ks = np.arange(0, n + 1)
        ui.chart(Chart("Probability Mass Function", "k Successes", "Probability",
                       [Series(ks, stats.binom.pmf(ks, n, p), "bar", color=[CURVE if i == k else SOFT for i in ks])], height=240))

        ui.about("Understanding the Binomial Distribution", """
            <p>The binomial distribution gives the probability of obtaining exactly k successes in n independent trials, where each trial has the same probability p of success.</p>
            <p><strong>Typical applications:</strong> pass/fail inspection (k defectives in n sampled items), survey responses, or attribute sampling in quality control.</p>
            <p><strong>Key properties:</strong> Mean = np, Variance = np(1−p). The distribution is symmetric when p = 0.5, right-skewed when p is small, and left-skewed when p is large.</p>
            <p><strong>Normal approximation:</strong> When np ≥ 5 and n(1−p) ≥ 5, the binomial is well-approximated by a normal distribution with mean np and std dev √(np(1−p)) — the basis of the Wald proportion CI.</p>
        """)


CATEGORIES = {
    "Hypothesis Testing": {"T-Test": t_test, "Power Analysis": power_analysis, "ANOVA / F-Test": anova, "Chi-Square": chi_square},
    "Sample Planning": {"Sample Size for a Proportion": proportion_size, "OC Curves": oc_curves},
    "Intervals": {"Confidence Intervals": confidence_intervals, "Tolerance Intervals": tolerance_intervals},
    "Proportions": {"Binomial Confidence Int.": binomial_interval, "Bayesian Binomial": bayesian_binomial, "Bayes' Theorem": bayes_theorem},
    "Distributions": {"Poisson": poisson, "Normal": normal, "Binomial": binomial},
}
