"""Run every page of the app and check the answers a user would see."""
import pytest
from streamlit.testing.v1 import AppTest

import guided
import ui

QUESTIONS = list(guided.PAGES)
SIZE, COMPARE, INTERVAL, CLEAN, BAYES = QUESTIONS
ADVANCED = {
    "Hypothesis Testing": ["T-Test", "Power Analysis", "ANOVA / F-Test", "Chi-Square"],
    "Sample Planning": ["Sample Size Determination", "OC Curves"],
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


def open_page(question):
    at = AppTest.from_file("../sampling_design.py", default_timeout=30).run()
    assert not at.exception, at.exception
    return pick(at, "What do you want to know?", question)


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


# --- Guided pages give the known answers for their starting examples ---
def test_sample_size_page():
    at = open_page(SIZE)
    assert headline(at) == "Take 63 samples in each group"
    pick(at, "What do you want to do?", "Compare one group with a reference value")
    assert headline(at) == "Take 32 samples"
    pick(at, "Where does that standard deviation come from?", "A guess or a small pilot sample")
    assert headline(at) == "Take 34 samples"


def test_compare_page():
    at = open_page(COMPARE)
    assert headline(at) == "They could have come from the same population"
    assert results(at)["t statistic"] == "-1.79"
    pick(at, "Sample 2 mean", 48.0)
    assert headline(at) == "It isn't plausible that they came from the same population"
    pick(at, "Smallest difference that matters in practice (0 to skip)", 10.0)
    assert headline(at).startswith("Statistically different, but")


def test_compare_flags_a_difference_in_spread():
    at = open_page(COMPARE)
    pick(at, "Sample 2 standard deviation", 20.0)
    assert headline(at) == "The averages are consistent, but the samples differ in another way"


def test_interval_page():
    at = open_page(INTERVAL)
    assert headline(at) == "42 is consistent with your sample"
    # Yield strength is judged with one tail. The two-sided interval is still shown.
    assert results(at)["95% confidence bound (one-sided)"] == "≤ 42.03"
    assert results(at)["95% confidence interval (two-sided)"] == "37.5 to 42.5"
    pick(at, "Sample mean", 38.0)
    assert headline(at) == "42 is not consistent with your sample"


def test_one_sided_direction():
    # A high average is no concern when only values below the reference matter.
    at = open_page(INTERVAL)
    pick(at, "Sample mean", 60.0)
    assert headline(at) == "42 is consistent with your sample"
    pick(at, "What would concern you?", "A true value on either side of the reference")
    assert headline(at) == "42 is not consistent with your sample"


def test_one_tail_detects_low_values_sooner():
    at = open_page(INTERVAL)
    pick(at, "Sample mean", 39.8)
    assert headline(at) == "42 is not consistent with your sample"
    pick(at, "What would concern you?", "A true value on either side of the reference")
    assert headline(at) == "42 is consistent with your sample"


def test_clean_samples_page():
    at = open_page(CLEAN)
    assert headline(at) == "Take 59 samples"
    assert results(at)["Rule of 3 check"] == "60 samples"


def test_bayesian_page():
    at = open_page(BAYES)
    assert headline(at) == "13 more passing tests needed"
    pick(at, "What are you testing?", "How common a problem is")
    assert headline(at) == "28 more clean samples needed"
    assert results(at)["Chance the rate is above 5%"] == "30.5%"


# --- Bad input gives a message, not a crash or a wrong answer ---
def test_unreadable_values_block_the_answer():
    at = open_page(INTERVAL)
    pick(at, "What do you have?", "All the measurements")
    pick(at, "Sample values", "40 41 abc 43")
    assert "abc" in at.error[0].value
    assert report(at)["answer"] is None


def test_more_found_than_tested():
    at = open_page(COMPARE)
    pick(at, "What do you have?", "Pass or fail counts")
    pick(at, "Sample 1 number found", 50)
    assert at.error and report(at)["answer"] is None


def test_identical_values():
    at = open_page(COMPARE)
    pick(at, "What do you have?", "All the measurements")
    pick(at, "Sample 1 values", "5 5 5")
    pick(at, "Sample 2 values", "5 5 5")
    assert at.error


@pytest.mark.parametrize("question", QUESTIONS)
def test_every_choice_runs(question):
    """Try every option of every radio button on the page, one and two choices deep."""
    at = open_page(question)
    for first in [(r.label, o) for r in at.main.radio for o in r.options]:
        at = pick(open_page(question), *first)
        for second in [(r.label, o) for r in at.main.radio for o in r.options if o != r.value]:
            # An earlier choice can remove a question, so skip those no longer shown.
            if second[0] in [r.label for r in at.main.radio]:
                pick(at, *second)
        assert report(at)["answer"], first


# --- Existing tools ---
@pytest.mark.parametrize("category,tool", [(c, t) for c, tools in ADVANCED.items() for t in tools])
def test_advanced_tool_runs(category, tool):
    at = open_tool(category, tool)
    assert report(at)["results"], "Results should reach the report"


def test_fixed_tools():
    at = open_tool("Hypothesis Testing", "T-Test")
    assert ("P-Value", "Two-tailed") in [(n, d) for n, _, d in report(at)["results"]]
    at = open_tool("Intervals", "Tolerance Intervals")
    assert results(at)["Tolerance Factor k"].startswith("3.12")
    at = open_tool("Intervals", "Confidence Intervals")
    pick(at, "Mean", 40.0)
    pick(at, "Std Dev", 3.5)
    pick(at, "n", 10)
    assert (results(at)["Lower bound"], results(at)["Upper bound"]) == ("37.50", "42.50")


def test_report_contents(monkeypatch):
    at = open_page(COMPARE)
    monkeypatch.setattr(ui.st, "session_state", type("State", (), {"report": report(at)}))
    page = ui.build_report(COMPARE)
    for text in ("They could have come from the same population", "Sample 1 mean", "-1.79", "Assumptions", "Welch"):
        assert text in page


def test_report_escapes_input(monkeypatch):
    blank = dict(inputs=[("Values", "<script>alert(1)</script>")], tables=[], answer=None, results=[],
                 warnings=[], method=[], assumptions=[])
    monkeypatch.setattr(ui.st, "session_state", type("State", (), {"report": blank}))
    assert "<script>" not in ui.build_report("x")
