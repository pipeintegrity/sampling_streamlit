"""The desktop app gives the same results as the Streamlit app, and doesn't need Streamlit."""
import subprocess
import sys
from pathlib import Path

import pytest

import advanced_tools
import common_tests
import report
from desktop_page import Page

TOOLS = {**common_tests.PAGES, **{name: run for tools in advanced_tools.CATEGORIES.values() for name, run in tools.items()}}
COMPARED = ("inputs", "tables", "answer", "results", "result_tables", "cards", "warnings", "method", "assumptions")


def enter(page, run, label, value):
    """Change one input and run the page again."""
    item = next(f for f in page.fields if f.label == label)
    page.values[item.key] = value
    return Page(run, page.values)


def test_runs_without_streamlit():
    code = "import sys; sys.modules.update(streamlit=None, plotly=None, pandas=None); import desktop_page, report, common_tests, advanced_tools"
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


@pytest.mark.parametrize("name", TOOLS)
def test_same_as_streamlit(name):
    """Every tool, for its starting values and for each option of every choice."""
    testing = pytest.importorskip("streamlit.testing.v1")

    def streamlit_record(picks):
        at = testing.AppTest.from_file("../sampling_design.py", default_timeout=30).run()
        if name in common_tests.PAGES:
            at.sidebar.radio[1].set_value(name).run()
        else:
            category = next(c for c, tools in advanced_tools.CATEGORIES.items() if name in tools)
            at.sidebar.radio[0].set_value("Advanced tools").run()
            at.sidebar.selectbox[0].set_value(category).run()
            at.sidebar.radio[1].set_value(name).run()
        for label, value in picks:
            next(w for w in [*at.main.radio, *at.main.selectbox] if w.label == label).set_value(value).run()
        assert not at.exception, at.exception
        return at.session_state["report"]

    start = Page(TOOLS[name], {})
    choices = [()] + [((f.label, option),) for f in start.fields if f.kind == "choice" for option in f.options if option != f.value]
    for picks in choices:
        page = Page(TOOLS[name], {})
        for label, value in picks:
            page = enter(page, TOOLS[name], label, value)
        assert not page.has_errors
        expected = streamlit_record(picks)
        for part in COMPARED:
            assert page.report[part] == expected[part], (picks, part)
        assert [c.title for c in page.report["charts"]] == [c.title for c in expected["charts"]]
        assert "<h1>" in report.build(name, page.report)


def test_invalid_input_is_marked():
    run = TOOLS["T-Test"]
    for entry in ("", "abc", "nan", "2.5", "1"):
        page = enter(Page(run, {}), run, "n (Sample 1)", entry)
        assert page.has_errors, entry
    assert not enter(Page(run, {}), run, "n (Sample 1)", "1,000").has_errors


def test_table_rows():
    run = TOOLS["ANOVA / F-Test"]
    rows = [["A", "1", "2", "10"], ["B", "2", "2", "10"], ["", "", "", ""]]
    page = enter(Page(run, {}), run, "Groups", rows)
    assert not page.has_errors and len(page.report["tables"][0][2]) == 2
    page = enter(page, run, "Groups", [*rows, ["C", "3", "", "10"]])
    assert page.has_errors


def test_inputs_are_kept_between_choices():
    run = TOOLS["Two-Sample Tests"]
    page = enter(Page(run, {}), run, "Sample 1 size (n)", "25")
    page = enter(page, run, "Data input", "Raw data")
    page = enter(page, run, "Data input", "Summary statistics")
    assert dict(page.report["inputs"])["Sample 1 size (n)"] == 25


def test_distant_value_on_the_normal_curve():
    run = TOOLS["Normal"]
    assert enter(Page(run, {}), run, "x (value of interest)", "-9").report["answer"][0] == "P(X ≤ -9) = 0.000%"


def test_large_poisson_rate_is_drawn_quickly():
    run = TOOLS["Poisson"]
    page = enter(Page(run, {}), run, "Rate λ (lambda)", "1000000")
    assert len(page.report["charts"][0].series[0].x) <= 200


def test_copied_text():
    text = Page(TOOLS["Two-Sample Tests"], {}).as_text()
    assert "Fail to reject H₀: μ₁ = μ₂" in text and "t statistic\t-1.789" in text


def test_interval_cards_show_both_intervals():
    page = Page(TOOLS["Confidence Intervals"], {})
    (_, title, words), = page.cards
    assert "confidence interval is and is not" in title and "94.40 to 105.60" in words and "95% of individual values lie" in words
    page = Page(TOOLS["Tolerance Intervals"], {})
    (_, title, words), = page.cards
    assert "tolerance interval is and is not" in title and "8.436 to 11.564" in words and "9.858 to 10.142" in words and "up to 1%" in words


def test_report_shows_the_information_cards():
    for name in TOOLS:
        page = Page(TOOLS[name], {})
        built = report.build(name, page.report)
        assert built.count('<section class="info">') == len(page.cards), name
        assert all(title in built and words in built for _, title, words in page.cards)
    assert "Do not stop sampling early" in report.build("x", Page(TOOLS["Acceptance Sampling"], {}).report)
