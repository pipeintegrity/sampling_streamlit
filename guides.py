"""Explanations shown on the common tests: a purpose and variables pull-down for each, and the stopping early card."""

SAMPLE_SIZE = """
**Purpose.** Determines how many samples to collect before sampling starts. Too few samples can miss a difference that matters. Too many waste time and money.

**Which study design to use**
- **Two-sample test:** you will compare two groups, such as pipe from two different lots.
- **One-sample test against a reference value:** you will compare one group with a fixed value, such as a specified minimum yield strength.
- **Estimation:** you want to estimate a mean or proportion to within a given margin, without testing a hypothesis.

**Variables**

| Variable | Meaning | Effect on n |
|---|---|---|
| Significance level (α) | Probability of a Type I error: rejecting H₀ when it is true. 0.05 is conventional. | Smaller α increases n |
| Power (1 − β) | Probability of detecting a difference of size δ when it exists. β is the Type II error rate. 0.80 is a common minimum. | Higher power increases n |
| Standard deviation (σ) | Variation among individual measurements, including measurement error. | Larger σ increases n |
| Minimum detectable difference (δ) | Smallest difference of practical concern. | Halving δ makes n about four times larger |
| Margin of error (E) | Half-width of the confidence interval (estimation only). | Halving E makes n about four times larger |
| Population size (N) | Matters only when n is more than about 10% of N. | A small population reduces n |
| Proportion (p) | Expected fraction with the characteristic. | For estimation, n is largest at p = 0.5 |

**Choosing α and β.** Consider the consequence of each error. When a missed difference is the more serious outcome, such as accepting understrength pipe, increase the power.

**Collect the full sample.** The stated α and power apply only if n is fixed in advance and the test is run once, after all the data are collected.
"""

TWO_SAMPLE = """
**Purpose.** Tests whether the difference between two independent samples is larger than sampling variation alone would plausibly produce.

**Which test to use**
- **Means (t-test):** are the population averages different? Welch's version does not assume equal variances and is the default.
- **Variances (F-test):** is one population more variable than the other? Use Brown-Forsythe with raw data when normality is doubtful.
- **Proportions (Fisher's exact test):** do the populations have different rates of a pass/fail characteristic?

Choose the test that answers your question before looking at the data. Running several and reporting the one that is significant raises the Type I error rate.

**Variables**

| Variable | Meaning |
|---|---|
| H₀, H₁ | The null hypothesis (no difference) and the alternative you are looking for evidence of. |
| Significance level (α) | Probability of rejecting H₀ when it is true. |
| p-value | Probability of a result at least this extreme if H₀ is true. It is not the probability that H₀ is true. |
| Mean (x̄), standard deviation (s), size (n) | Summary statistics of each sample. |
| Occurrences (x) | Number of items with the characteristic (proportions only). |
| Practical significance threshold | Smallest difference of engineering concern. Large samples can make trivial differences statistically significant. |
| Minimum detectable difference | True difference the test would detect with power 0.80. Smaller differences could easily be missed. |

**One-sided or two-sided.** Use ≠ when a difference in either direction matters. Use < or > only when a single direction matters and it was chosen in advance.

**Interpretation.** Failing to reject H₀ does not show that the populations are the same. It means the data are consistent with no difference.
"""

ONE_SAMPLE = """
**Purpose.** Estimates a population mean or proportion with a confidence interval, and tests whether a reference value is consistent with the sample.

**When to use it.** For example, to judge whether measured yield strengths are consistent with a specified minimum, or whether an observed rate is consistent with a target rate.

**Variables**

| Variable | Meaning |
|---|---|
| Mean (x̄), standard deviation (s), size (n) | Summary statistics of the sample. |
| Occurrences (x) | Number of items with the characteristic (proportions only). |
| Confidence level (1 − α) | Long-run proportion of intervals, calculated this way, that contain the true value. |
| Reference value (μ₀ or p₀) | The fixed value being tested, such as a specified minimum. |
| H₁ | The direction of concern. For yield strength against a minimum, use μ < μ₀. |
| t statistic | Distance between x̄ and μ₀, in standard errors (s / √n). |
| p-value | Probability of a result at least this extreme if H₀ is true. It is not the probability that H₀ is true. |
| Practical significance threshold | Smallest difference from μ₀ of engineering concern. |

**Interpretation.** Failing to reject H₀ means the reference value can't be ruled out. It does not prove that the reference value is correct.
"""

ACCEPTANCE = """
**Purpose.** Determines how many items to inspect, and how many nonconforming items to allow, to demonstrate at a stated confidence level that the proportion nonconforming in the population is no more than a limit.

**When to use it.** Each item is classified as conforming or nonconforming, and you need to show that nonconforming items are rare.

**Variables**

| Variable | Meaning | Effect on n |
|---|---|---|
| Maximum proportion nonconforming (p) | The limit you need to demonstrate. | A smaller limit increases n |
| Confidence level (1 − α) | If the true proportion were at the limit, the plan would pass with probability no greater than α. | Higher confidence increases n |
| Acceptance number (c) | Largest number of nonconforming items for which the plan still passes. | A larger c increases n |
| Lot size (N) | Matters only when n is more than about 10% of N. | A small lot reduces n |

**Choosing c.** With c = 0, n is smallest, but a single nonconforming item fails the plan even when the population is acceptable. A larger c tolerates occasional nonconforming items at the cost of more samples. The limit and confidence demonstrated are the same.

**Interpretation.** Passing shows that the proportion nonconforming is no more than the limit. It does not show that there are no nonconforming items.
"""

BAYESIAN = """
**Purpose.** Combines what was known before testing (the prior) with test results to give an updated probability (the posterior).

**Which model to use**
- **Hypothesis (sequential testing):** a statement that is either true or false for the whole population, such as "yield strength is at least 42 ksi", checked by repeated imperfect tests.
- **Proportion (beta-binomial):** the fraction of a population that is nonconforming, when each sampled item is classified correctly.

**Variables: hypothesis**

| Variable | Meaning |
|---|---|
| Prior probability, P(H) | Probability that H is true, judged before testing. |
| P(pass given H true) | Probability that a test passes when H is true. |
| P(pass given H false) | Probability that a test passes when H is false. The closer it is to the value above, the less each test tells you. |
| Target posterior probability | Probability of H at which you will accept it. |

**Variables: proportion**

| Variable | Meaning |
|---|---|
| Prior α and β | Shape of the Beta prior. They act like α nonconforming and β conforming items seen before sampling. This α is not the significance level. |
| Sampled (n), nonconforming (x) | Results so far. |
| Maximum proportion nonconforming (p) | The limit you need to demonstrate. |

**Interpretation.** The posterior is a direct probability statement, unlike a confidence level, but it depends on the prior. Check the sensitivity table, and fix the prior, target and stopping rule before testing starts.
"""

# Shown as an information card, so this one is HTML.
STOPPING_EARLY = """
<p><strong>The plan is valid only if n and c are fixed before sampling and the result is judged once, when all n items have been inspected.</strong></p>
<p><strong>Stopping before n is reached.</strong> A short run without nonconforming items is weak evidence. If 5% of the population is nonconforming,
20 samples would still contain none 36% of the time. With 0 found in 20, the 95% upper confidence bound is 13.9%, not 5%.</p>
<p><strong>Checking as you go and stopping when the result looks good.</strong> Every look is another chance to pass by luck, so the error rate accumulates.
Suppose the true proportion is exactly 5%, and you stop the first time the 95% upper bound falls to 5% or less:</p>
<table style="border-collapse: collapse; margin: 8px 0 12px;">
<tr><th style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">Sampling continues for up to</th><th style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">Probability of wrongly passing</th></tr>
<tr><td style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">59 samples (one look, c = 0)</td><td style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">4.8%</td></tr>
<tr><td style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">100 samples</td><td style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">7.5%</td></tr>
<tr><td style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">200 samples</td><td style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">11.7%</td></tr>
<tr><td style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">500 samples</td><td style="padding: 4px 16px 4px 0; border-bottom: 1px solid #FDE68A; text-align: left;">18.3%</td></tr>
</table>
<p>The confidence is then no longer 95%, even though each calculation says it is.</p>
<p><strong>Adding samples after a failure</strong> is the same problem. A larger plan has to be chosen at the start.</p>
<p><strong>What to do instead:</strong> fix n and c in writing and complete the plan. Stopping early because the acceptance number has been exceeded is safe,
since the plan has already failed. If you need interim looks, use a sequential sampling plan designed for them.</p>
"""
