"""Run every page of the app and check the answers a user would see."""
import pytest
from streamlit.testing.v1 import AppTest

import common_tests
import report as report_page
import ui

TESTS = list(common_tests.PAGES)
SIZE, COMPARE, INTERVAL, ACCEPT, BAYES = TESTS
ADVANCED = {
    "Hypothesis Testing": ["T-Test", "Power Analysis", "ANOVA / F-Test", "Chi-Square"],
    "Sample Planning": ["Sample Size for a Proportion", "OC Curves"],
    "Intervals": ["Confidence Intervals", "Tolerance Intervals"],
    "Proportions": ["Binomial Confidence Int.", "Bayesian Binomial", "Bayes' Theorem"],
    "Distributions": ["Poisson", "Normal", "Binomial"],
}


def pick(at, label, value):
    """Set the radio, select box, number, text or checkbox that has this label."""
    for group in (at.radio, at.selectbox, at.number_input, at.text_area, at.checkbox):
        for widget in group:
            if widget.label == label:
                widget.set_value(value).run()
                assert not at.exception, at.exception
                return at
    raise AssertionError(f"No widget labelled {label!r}")


def open_page(name):
    at = AppTest.from_file("../sampling_design.py", default_timeout=30).run()
    assert not at.exception, at.exception
    return pick(at, "Select Test", name)


def open_tool(category, tool):
    at = AppTest.from_file("../sampling_design.py", default_timeout=30).run()
    pick(at, "Section", "Advanced tools")
    pick(at, "Select Category", category)
    return pick(at, "Select Tool", tool)


def report(at):
    return at.session_state["report"]


def headline(at):
    return report(at)["answer"][0]


def results(at):
    return {name: value for name, value, _ in report(at)["results"]}


# --- Pages give the known answers for their starting examples ---
def test_names_are_unique():
    names = TESTS + [tool for tools in ADVANCED.values() for tool in tools]
    assert len(names) == len(set(names))


def test_sample_size_page():
    at = open_page(SIZE)
    assert headline(at) == "n = 63 per group"
    pick(at, "Study design", common_tests.ONE_SAMPLE)
    assert headline(at) == "n = 32"
    pick(at, "Basis for σ", "Estimated from the sample (t)")
    assert headline(at) == "n = 34"
    pick(at, "Basis for σ", "Known (z)")
    pick(at, "Alternative hypothesis", "One-sided")
    assert headline(at) == "n = 25"


def test_means():
    at = open_page(COMPARE)
    assert headline(at) == "Fail to reject H₀: μ₁ = μ₂"
    assert results(at)["t statistic"] == "-1.789"
    pick(at, "Sample 2 mean (x̄)", 48.0)
    assert headline(at) == "Reject H₀: μ₁ = μ₂"
    pick(at, "Practical significance threshold (0 = none)", 10.0)
    assert "below the practical significance threshold" in report(at)["answer"][1]


def test_one_conclusion_and_one_p_value():
    """Means and variances are never tested together, whatever the data look like."""
    for parameter in (common_tests.MEANS, common_tests.VARIANCES, common_tests.PROPORTIONS):
        at = pick(open_page(COMPARE), "Parameter to test", parameter)
        assert [name for name, _, _ in report(at)["results"]].count("p-value") == 1
    at = pick(open_page(COMPARE), "Sample 2 mean (x̄)", 48.0)
    assert not any("ariance" in name or "deviation" in name for name in results(at))


def test_one_sided_means():
    at = open_page(COMPARE)
    pick(at, "Alternative hypothesis (H₁)", "μ₁ < μ₂")
    assert headline(at) == "Reject H₀: μ₁ ≥ μ₂"
    pick(at, "Alternative hypothesis (H₁)", "μ₁ > μ₂")
    assert headline(at) == "Fail to reject H₀: μ₁ ≤ μ₂"


def test_variances():
    at = pick(open_page(COMPARE), "Parameter to test", common_tests.VARIANCES)
    assert headline(at) == "Fail to reject H₀: σ₁² = σ₂²"
    pick(at, "Sample 2 standard deviation (s)", 20.0)
    assert headline(at) == "Reject H₀: σ₁² = σ₂²"
    assert results(at)["F statistic"] == "0.062"


def test_interval_page():
    at = open_page(INTERVAL)
    assert headline(at) == "Fail to reject H₀: μ ≥ 42"
    # Yield strength is judged with one tail. The two-sided interval is still shown.
    assert results(at)["95% one-sided confidence bound"] == "≤ 42.03"
    assert results(at)["95% two-sided confidence interval"] == "37.5 to 42.5"
    pick(at, "Sample mean (x̄)", 38.0)
    assert headline(at) == "Reject H₀: μ ≥ 42"


def pulldown(at, label):
    return next(" ".join(m.value for m in e.markdown) for e in at.expander if e.label == label)


def test_interval_guide_separates_mean_from_population():
    at = open_page(INTERVAL)
    text = next(h.proto.body for h in at.get("html") if "What the confidence interval does and does not mean" in h.proto.body)
    assert "37.5 to 42.5" in text  # confidence interval for the mean
    assert "28.12 to 51.88" in text  # 40 +/- 3.393 x 3.5, the 95%/95% tolerance interval


@pytest.mark.parametrize("name", TESTS)
def test_every_common_test_explains_itself(name):
    text = pulldown(open_page(name), "Purpose and variables")
    assert "**Purpose.**" in text and "| Variable |" in text


def test_incomplete_acceptance_sample_is_flagged():
    at = open_page(ACCEPT)
    assert not report(at)["warnings"]
    pick(at, "Items inspected", 20)
    assert "20 of the 59 planned" in report(at)["warnings"][0]
    assert any("Do not stop sampling early" in h.proto.body and "weak evidence" in h.proto.body for h in at.get("html"))
    assert results(at)["95% upper confidence bound on p"] == "0.1391"


def test_one_sided_direction():
    # A high mean is no concern when only values below the reference matter.
    at = open_page(INTERVAL)
    pick(at, "Sample mean (x̄)", 60.0)
    assert headline(at) == "Fail to reject H₀: μ ≥ 42"
    pick(at, "Alternative hypothesis (H₁)", "μ ≠ μ₀")
    assert headline(at) == "Reject H₀: μ = 42"


def test_one_tail_detects_low_values_sooner():
    at = open_page(INTERVAL)
    pick(at, "Sample mean (x̄)", 39.8)
    assert headline(at).startswith("Reject")
    pick(at, "Alternative hypothesis (H₁)", "μ ≠ μ₀")
    assert headline(at).startswith("Fail to reject")


def test_acceptance_page():
    at = open_page(ACCEPT)
    assert headline(at) == "n = 59, c = 0"
    assert results(at)["Rule of three"] == "60"


def test_bayesian_page():
    at = open_page(BAYES)
    assert headline(at) == "13 additional passing tests required"
    pick(at, "Model", "Proportion (beta-binomial)")
    assert headline(at) == "28 additional conforming samples required"
    assert results(at)["P(p > 0.05)"] == "0.305"


# --- Bad input gives a message, not a crash or a wrong answer ---
def test_unreadable_values_block_the_answer():
    at = open_page(INTERVAL)
    pick(at, "Data input", "Raw data")
    pick(at, "Sample data", "40 41 abc 43")
    assert "abc" in at.error[0].value
    assert report(at)["answer"] is None


def test_more_occurrences_than_sampled():
    at = pick(open_page(COMPARE), "Parameter to test", common_tests.PROPORTIONS)
    pick(at, "Sample 1 occurrences (x)", 50)
    assert at.error and report(at)["answer"] is None


@pytest.mark.parametrize("parameter", [common_tests.MEANS, common_tests.VARIANCES])
def test_identical_values(parameter):
    at = pick(open_page(COMPARE), "Parameter to test", parameter)
    pick(at, "Data input", "Raw data")
    pick(at, "Sample 1 data", "5 5 5")
    pick(at, "Sample 2 data", "5 5 5")
    assert at.error and report(at)["answer"] is None


@pytest.mark.parametrize("name", TESTS)
def test_every_choice_runs(name):
    """Try every option of every radio button on the page, one and two choices deep."""
    at = open_page(name)
    for first in [(r.label, o) for r in at.main.radio for o in r.options]:
        at = pick(open_page(name), *first)
        for second in [(r.label, o) for r in at.main.radio for o in r.options if o != r.value]:
            # An earlier choice can remove a question, so skip those no longer shown.
            if second[0] in [r.label for r in at.main.radio]:
                pick(at, *second)
        assert report(at)["answer"], first
        make_report(at)


# --- Existing tools ---
@pytest.mark.parametrize("category,tool", [(c, t) for c, tools in ADVANCED.items() for t in tools])
def test_advanced_tool_runs(category, tool):
    at = open_tool(category, tool)
    headline, _, variant = report(at)["answer"]
    assert headline and variant == ("danger" if headline.startswith("Reject") else "success"), "Green, or red when H₀ is rejected"
    assert make_report(at).count("<svg") == len(report(at)["charts"])


def test_fixed_tools():
    at = open_tool("Hypothesis Testing", "T-Test")
    assert ("P-Value", "Two-tailed") in [(n, d) for n, _, d in report(at)["results"]]
    at = open_tool("Intervals", "Tolerance Intervals")
    assert results(at)["Tolerance Factor k"].startswith("3.12")
    at = open_tool("Intervals", "Confidence Intervals")
    pick(at, "Mean", 40.0)
    pick(at, "Std Dev", 3.5)
    pick(at, "n", 10)
    assert report(at)["answer"][0] == "95% confidence interval: 37.50 to 42.50"


def test_report_contents(monkeypatch):
    at = open_page(COMPARE)
    monkeypatch.setattr(ui.st, "session_state", type("State", (), {"report": report(at)}))
    page = ui.build_report(COMPARE)
    for text in ("Fail to reject H₀", "Sample 1 mean", "-1.789", "Assumptions", "Welch"):
        assert text in page


def test_report_escapes_input(monkeypatch):
    blank = dict(inputs=[("Values", "<script>alert(1)</script>")], tables=[], answer=None, results=[],
                 warnings=[], method=[], assumptions=[])
    monkeypatch.setattr(ui.st, "session_state", type("State", (), {"report": blank}))
    assert "<script>" not in ui.build_report("x", project="<script>", author="<script>", notes="<script>")


def make_report(at, **details):
    return report_page.build("Title", report(at), **details)


def test_report_details_are_optional():
    at = open_page(ACCEPT)
    assert "Prepared by" not in make_report(at) and "<h2>Notes" not in make_report(at)
    page = make_report(at, project="Line 12", author="A. Person", notes="First line\nSecond line")
    assert all(words in page for words in ("Line 12", "A. Person", "First line\nSecond line"))


@pytest.mark.parametrize("name", TESTS)
def test_common_report_has_a_chart(name):
    page = make_report(open_page(name))
    assert "<svg" in page and "nan" not in page.split("<svg")[1].split("</svg>")[0]


def test_one_sided_interval_is_drawn_open():
    at = open_page(INTERVAL)
    assert "one-sided confidence bound</figcaption>" in make_report(at) and "<polygon" in make_report(at)
    pick(at, "Alternative hypothesis (H₁)", "μ ≠ μ₀")
    assert "<polygon" not in make_report(at)
