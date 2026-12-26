"""The desktop window. Skipped where tkinter or a screen isn't available."""
import pytest

tk = pytest.importorskip("tkinter")

import desktop_app


@pytest.fixture(scope="module")
def app():
    try:
        window = desktop_app.App()
    except tk.TclError as error:
        pytest.skip(str(error))
    problems = []
    window.report_callback_exception = lambda *problem: problems.append(problem)
    yield window
    window.destroy()
    assert not problems


def settle(app):
    for _ in range(5):
        app.update()


def field(app, label):
    return next(f for f in app.page.fields if f.label == label)


def type_in(app, label, text):
    app.widgets[field(app, label).key][0].variable.set(text)
    app.after(desktop_app.DELAY + 60, lambda: app.setvar("typed", 1))
    app.wait_variable("typed")
    settle(app)


def shown(widget):
    words = [widget.cget("text")] if widget.winfo_class() in ("Label", "TLabel") else []
    return words + [w for child in widget.winfo_children() for w in shown(child)]


@pytest.mark.parametrize("name", [name for tools in desktop_app.SECTIONS.values() for name in tools])
def test_every_tool_opens(app, name):
    app.open_tool(name)
    settle(app)
    assert app.nav.selection() == (name,)
    assert app.can_report
    assert app.page.report["results"] == [] or app.page.report["results"][0][1] in shown(app.results)


def test_layout_settles(app):
    """Wrapped text must not keep resizing its neighbors."""
    for width in range(900, 1300, 57):
        app.geometry(f"{width}x700")
        for name in desktop_app.common_tests.PAGES:
            app.open_tool(name)
            steps = 0
            while app.tk.dooneevent(tk._tkinter.DONT_WAIT):
                steps += 1
                assert steps < 20000, (name, width)


def test_typing_updates_the_results(app):
    app.open_tool("Two-Sample Tests")
    app.reset()
    type_in(app, "Sample 2 mean (x̄)", "48")
    assert "Reject H₀: μ₁ = μ₂" in shown(app.results)


def test_invalid_entry_hides_the_results(app):
    app.open_tool("Two-Sample Tests")
    app.reset()
    type_in(app, "Sample 1 size (n)", "x")
    assert not app.can_report and str(app.save_button.cget("state")) == "disabled"
    assert "t statistic" not in shown(app.results) and "Enter a whole number." in shown(app.form)
    type_in(app, "Sample 1 size (n)", "10")
    assert app.can_report


def test_arrows_stay_within_limits(app):
    app.open_tool("Sample Size Determination")
    app.reset()
    box = app.widgets[field(app, "Significance level (α)").key][0]
    box.event_generate("<<Increment>>")
    assert box.get() == "0.06"
    for _ in range(9):
        box.event_generate("<<Decrement>>")
    assert box.get() == "0.001"


def test_inputs_are_kept_when_switching(app):
    app.open_tool("Poisson")
    type_in(app, "k (number of events)", "7")
    app.open_tool("Normal")
    app.open_tool("Poisson")
    assert field(app, "k (number of events)").value == 7
    app.reset()
    assert field(app, "k (number of events)").value == 3


def test_table_paste(app):
    app.open_tool("ANOVA / F-Test")
    app.reset()
    app.clipboard_clear()
    app.clipboard_append("L1\t40\t3\t12\nL2\t41\t3\t12\nL3\t45\t3\t12\nL4\t44\t3\t12\n")
    app.widgets[("table", "anova")][0].grid_slaves(row=1, column=0)[0].event_generate("<<Paste>>")
    app.after_cancel(app.waiting)
    app.run()
    assert [row[0] for row in app.page.report["tables"][0][2]] == ["L1", "L2", "L3", "L4"]


def test_save_and_copy(app, tmp_path, monkeypatch):
    app.open_tool("Acceptance Sampling")
    app.reset()
    app.details = {"project": "Line 12", "author": "", "notes": ""}
    path = tmp_path / "report.html"
    monkeypatch.setattr(desktop_app.filedialog, "asksaveasfilename", lambda **_: str(path))
    app.save_report()
    page = path.read_text(encoding="utf-8")
    assert "n = 59, c = 0" in page and "Line 12" in page and "<svg" in page
    app.copy_results()
    assert "n = 59, c = 0" in app.clipboard_get()


def test_report_includes_a_change_still_being_typed(app):
    app.open_tool("Acceptance Sampling")
    app.reset()
    app.widgets[field(app, "Maximum proportion nonconforming (p)").key][0].variable.set("0.03")
    app.copy_results()
    assert "n = 99, c = 0" in app.clipboard_get()


def test_report_details(app):
    app.details = {"project": "", "author": "", "notes": ""}
    app.edit_details()
    window = app.details_window
    entries = [w for w in window.winfo_children() if w.winfo_class() == "TEntry"]
    entries[0].insert(0, "Segment 4")
    buttons = [b for frame in window.winfo_children() if frame.winfo_class() == "TFrame" for b in frame.winfo_children()]
    buttons[-1].invoke()
    assert app.details["project"] == "Segment 4" and not window.winfo_exists()
