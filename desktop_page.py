"""The desktop version of the interface in toolkit.py.

A Page runs one test and records what it asked for and what it found. The window in desktop_app.py
then draws that record. Nothing here needs a screen, so every test can be checked without one.
"""
import contextlib
import math
from dataclasses import dataclass, field

import report
import toolkit
from charts import Interval


@dataclass
class Field:
    kind: str  # integer, number, choice, check, text, table or heading
    label: str
    key: tuple = ()
    value: object = None
    text: str = ""
    options: list = field(default_factory=list)
    help: str = ""
    low: float = None
    high: float = None
    step: float = None
    error: str = ""
    note: str = ""
    columns: list = field(default_factory=list)
    row_names: list = None

    def shape(self):
        """What the input looks like, apart from its value. The form is rebuilt when this changes."""
        return self.kind, self.label, self.key, tuple(self.options)

    def limits(self):
        if self.low is None and self.high is None:
            return ""
        if self.high is None:
            return f"{self.low:g} or more" if self.low == 0 or self.low > 1e-6 else "above 0"
        return f"{self.high:g} or less" if self.low is None else f"{self.low:g} to {self.high:g}"


class Area(contextlib.AbstractContextManager):
    """A place on the page, used in a with block."""

    def __init__(self, page, side):
        self.page, self.side = page, side

    def __enter__(self):
        self.before, self.page.side = self.page.side, self.side or self.page.side

    def __exit__(self, *_):
        self.page.side = self.before


class Page:
    """One run of a test. values holds what the user has entered, by input key, and is kept between runs."""

    def __init__(self, run, values):
        self.values = values
        self.title = self.caption_text = ""
        self.guide = None  # Markdown
        self.reading = []  # (title, HTML) background reading
        self.fields, self.messages, self.cards = [], [], []
        self.report = report.empty()
        self.side = "right"
        toolkit.use(self)
        run()

    @property
    def has_errors(self):
        return any(f.error for f in self.fields)

    # --- Layout ---
    def page(self, title, caption, guide=None, split=True):
        self.title, self.caption_text, self.guide = title, caption, guide
        return (Area(self, "left"), Area(self, "right")) if split else None

    def columns(self, count):
        return [Area(self, None) for _ in range(count if isinstance(count, int) else len(count))]

    def heading(self, words):
        self.fields.append(Field("heading", words))

    subheader = heading

    def caption(self, words):
        """A remark. Beside the inputs, it belongs to the input just above it."""
        if self.side == "left" and self.fields:
            self.fields[-1].note = words
        else:
            self.messages.append(("note", words))

    def error(self, words):
        self.messages.append(("error", words))

    def info(self, words):
        self.messages.append(("info", words))

    # --- Inputs ---
    def number_input(self, label, value=0.0, min_value=None, max_value=None, step=None, format=None, help=None, key=None):
        whole = isinstance(value, int)
        item = Field("integer" if whole else "number", label, ("number", key or label, value, min_value), value, help=help or "",
                     low=min_value, high=max_value, step=step)
        item.text = self.values.get(item.key, f"{value}" if whole else f"{value:.10g}")
        try:
            number = float(item.text.replace(",", "") if whole else item.text)
            if not math.isfinite(number) or whole and number != int(number):
                raise ValueError
            number = int(number) if whole else number
            if (min_value is not None and number < min_value) or (max_value is not None and number > max_value):
                item.error = f"Enter a value: {item.limits()}."
            else:
                item.value = number
        except ValueError:
            item.error = "Enter a whole number." if whole else "Enter a number."
        self.fields.append(item)
        self.report["inputs"].append((label, item.value))
        return item.value

    def _choice(self, label, options, index=0, help=None, key=None):
        options = list(options)
        item = Field("choice", label, ("choice", key or label, *options), options=options, help=help or "")
        item.value = self.values.get(item.key, options[index])
        self.fields.append(item)
        self.report["inputs"].append((label, item.value))
        return item.value

    radio = selectbox = _choice

    def checkbox(self, label, value=False, key=None, help=None):
        item = Field("check", label, ("check", key or label), help=help or "")
        item.value = self.values.get(item.key, value)
        self.fields.append(item)
        self.report["inputs"].append((label, "Yes" if item.value else "No"))
        return item.value

    def text_area(self, label, value="", key=None, height=None, help=None):
        item = Field("text", label, ("text", key or label), help=help or "")
        item.value = self.values.get(item.key, value)
        self.fields.append(item)
        self.report["inputs"].append((label, " ".join(item.value.split())))
        return item.value

    def table_input(self, title, columns, rows, key, row_names=None):
        """An editable table. A column is text or numbers, as in the first starting row. Returns the complete rows."""
        item = Field("table", title, ("table", key), columns=columns, row_names=row_names)
        item.value = self.values.get(item.key, [[f"{c:g}" if not isinstance(c, str) else c for c in row] for row in rows])
        self.fields.append(item)
        complete, names = [], []
        for number, cells in enumerate(item.value):
            if not any(c.strip() for c in cells):
                continue
            row = []
            for start, cell in zip(rows[0], cells):
                if isinstance(start, str):
                    row.append(cell.strip() or f"Row {number + 1}")
                    continue
                try:
                    value = float(cell)
                    if not math.isfinite(value):
                        raise ValueError
                    row.append(int(value) if value == int(value) and isinstance(start, int) else value)
                except ValueError:
                    item.error = f"Row {number + 1} needs a number in every column, or leave the whole row blank."
            complete.append(row)
            names.append(row_names[number] if row_names and number < len(row_names) else f"Row {number + 1}")
        if row_names is None:
            self.report["tables"].append((title, columns, complete))
        else:
            self.report["tables"].append((title, ["", *columns], [[name, *row] for name, row in zip(names, complete)]))
        # Rows with a problem can't be calculated. The window shows the error and no results.
        return [row for row in complete if len(row) == len(columns)]

    # --- Results ---
    def answer(self, headline, detail, variant="success"):
        self.report["answer"] = (headline, detail, variant)

    def result_card(self, title, value, unit="", description="", variant="default"):
        self.report["results"].append((title, f"{value} {unit}".strip(), description))

    def caution(self, words):
        self.report["warnings"].append(words)

    def chart(self, item):
        self.report["charts"].append(item)

    def report_interval(self, title, estimate, low, high, reference=None, reference_label="", axis=""):
        self.report["intervals"].append(Interval(title, estimate, low, high, reference, reference_label, axis))

    def result_table(self, title, columns, rows, plain=False):
        self.report["result_tables"].append((title, columns, rows))

    def notes(self, method, assumptions):
        self.report["method"].append(method)
        self.report["assumptions"].extend(assumptions)

    def insight_box(self, title, content_html):
        """An important card, always shown beside the inputs or the results."""
        self.cards.append((self.side, title, content_html))
        self.report["cards"].append((title, content_html))

    def about(self, title, content_html):
        self.reading.append((title, content_html))

    # --- Text for the clipboard ---
    def as_text(self):
        r = self.report
        lines = [self.title, ""]
        if r["answer"]:
            lines += [r["answer"][0], r["answer"][1], ""]
        lines += [f"Caution: {w}" for w in r["warnings"]] + [""] * bool(r["warnings"])
        if r["results"]:
            lines += ["Results"] + [f"{name}\t{value}" for name, value, _ in r["results"]] + [""]
        for title, columns, rows in r["result_tables"]:
            lines += [title, "\t".join(map(str, columns))] + ["\t".join(map(str, row)) for row in rows] + [""]
        lines += ["Inputs"] + [f"{name}\t{value}" for name, value in r["inputs"]]
        for title, columns, rows in r["tables"]:
            lines += ["", title, "\t".join(map(str, columns))] + ["\t".join(map(str, row)) for row in rows]
        return "\n".join(lines) + "\n"
