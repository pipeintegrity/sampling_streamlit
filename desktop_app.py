"""The desktop app. It needs numpy and scipy, not Streamlit. Run with: python desktop_app.py"""
import re
import sys
import tempfile
import tkinter as tk
import webbrowser
from html.parser import HTMLParser
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk

import numpy as np

import advanced_tools
import charts
import common_tests
import report
from desktop_page import Page

APP_NAME = "Sampling Statistics Explorer"
ICONS = Path(__file__).parent / "icon"
SECTIONS = {"Common tests": common_tests.PAGES, **advanced_tools.CATEGORIES}
BACK, SURFACE, BORDER, INK, MUTED = "#F1F5F9", "#FFFFFF", "#CBD5E1", "#0F172A", "#475569"
ACCENT, ACCENT_DARK, ACCENT_SOFT, RED = "#4338CA", "#312E81", "#E0E7FF", "#BE123C"
NAV = "#DBE4F0"
DELAY = 300  # milliseconds to wait after typing before recalculating


# --- Rich text --------------------------------------------------------------
class _Html(HTMLParser):
    """Turn the small amount of HTML in the information cards into tagged text."""

    def __init__(self, source):
        super().__init__()
        self.runs, self.bold, self.italic, self.bullet = [], 0, 0, False
        self.feed(re.sub(r"\s+", " ", source))

    def handle_starttag(self, tag, attrs):
        self.bold += tag in ("strong", "b")
        self.italic += tag == "em"
        if tag == "li":
            self.bullet = True
            self.runs.append(("•  ", ("bullet",)))
        if tag == "p" and "bold" in dict(attrs).get("style", ""):
            self.runs.append(("", ("bold",)))

    def handle_endtag(self, tag):
        self.bold -= tag in ("strong", "b")
        self.italic -= tag == "em"
        if tag in ("p", "li"):
            self.runs.append(("\n", ("bullet",) if tag == "li" else ("body",)))
            self.bullet = False

    def handle_data(self, data):
        if self.runs and self.runs[-1][0].endswith("\n") or not self.runs:
            data = data.lstrip()
        if data:
            style = "bold" if self.bold else "italic" if self.italic else "body"
            self.runs.append((data, (style, "bullet") if self.bullet else (style,)))


def html_runs(source):
    return _Html(source).runs


def markdown_runs(source):
    """The bold text, bullets and tables used in guides.py. Table rows become a term with its meaning below."""
    runs, header = [], None
    for line in source.strip().splitlines():
        line = line.strip()
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if header is None:
                header = cells
            elif not set(line) <= set("|- "):
                runs += [(cells[0] + "\n", ("term",)), (cells[1] + "\n", ("meaning",))]
                runs += [(f"{name}: {cell}\n", ("meaning", "soft")) for name, cell in zip(header[2:], cells[2:])]
            continue
        header = None
        if not line:
            continue
        bullet = line.startswith("- ")
        if bullet:
            runs.append(("•  ", ("bullet",)))
            line = line[2:]
        for i, part in enumerate(line.split("**")):
            if part:
                runs.append((part, ("bold" if i % 2 else "body",) + (("bullet",) if bullet else ())))
        runs.append(("\n", ("bullet",) if bullet else ("body",)))
    return runs


# --- Widgets ----------------------------------------------------------------
def mark_image(root, shape, on, size):
    """A smooth radio button or check box. The built-in ones look jagged."""
    grid = (np.arange(size * 4) + 0.5) / (size * 4) * 16  # drawn at 4 times the size on a 16 by 16 grid
    x, y = np.meshgrid(grid, grid)
    if shape == "Radiobutton":
        distance = np.hypot(x - 8, y - 8)
        edge, middle, mark = distance < 7.4, distance < (7.4 if on else 6.2), distance < 3
    else:
        def box(half, corner=2.5):
            return np.hypot(np.maximum(abs(x - 8) - half + corner, 0), np.maximum(abs(y - 8) - half + corner, 0)) < corner

        def stroke(x0, y0, x1, y1):
            t = np.clip(((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
            return np.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0)) < 1.05
        edge, middle, mark = box(7.2), box(7.2 if on else 6), stroke(4.4, 8.3, 7, 10.9) | stroke(7, 10.9, 11.7, 5.4)

    def rgb(color):
        return np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], float)
    pixels = np.tile(rgb(SURFACE), (size * 4, size * 4, 1))
    pixels[edge] = rgb(ACCENT if on else "#64748B")
    pixels[middle] = rgb(ACCENT if on else SURFACE)
    if on:
        pixels[mark] = rgb(SURFACE)
    pixels = np.concatenate([pixels, np.tile(rgb(SURFACE), (size * 4, size // 3 * 4, 1))], axis=1)  # a gap before the label
    width = size + size // 3
    smooth = pixels.reshape(size, 4, width, 4, 3).mean(axis=(1, 3)).round().astype(np.uint8)
    return tk.PhotoImage(master=root, data=b"P6 %d %d 255 " % (width, size) + smooth.tobytes(), format="PPM")


def wrap_to_width(label, smallest=60):
    """Wrap a label's text at its own width. Small changes are ignored, or neighbors could resize each other forever."""
    def fit(event):
        width = max(event.width - 4, smallest)
        if abs(int(str(label.cget("wraplength"))) - width) > 6:
            label.configure(wraplength=width)
    label.bind("<Configure>", fit)
    return label


class RichText(tk.Text):
    """Read-only formatted text. With fit=True it is as tall as its contents."""

    def __init__(self, parent, fonts, fit=False, background=SURFACE, **options):
        super().__init__(parent, wrap="word", borderwidth=0, highlightthickness=0, background=background, foreground=INK,
                         font=fonts["body"], cursor="arrow", padx=14, pady=10, spacing3=5, takefocus=0 if fit else 1,
                         height=1, width=10, **options)
        self.fit = fit
        self.tag_configure("title", font=fonts["heading"], spacing1=6, spacing3=6)
        self.tag_configure("bold", font=fonts["bold"])
        self.tag_configure("italic", font=fonts["italic"])
        self.tag_configure("bullet", lmargin1=8, lmargin2=22)
        self.tag_configure("term", font=fonts["bold"], spacing1=4, spacing3=0, lmargin1=8)
        self.tag_configure("meaning", lmargin1=22, lmargin2=22, spacing3=0)
        self.tag_configure("soft", foreground=MUTED)
        if fit:
            self.bind("<Configure>", lambda _: self.after_idle(self._fit))

    def show(self, runs):
        self.configure(state="normal")
        self.delete("1.0", "end")
        for words, tags in runs:
            self.insert("end", words, tags)
        while self.get("end-2c") == "\n":
            self.delete("end-2c")
        self.configure(state="disabled")

    def _fit(self):
        if not self.winfo_exists():
            return
        pixels = self.count("1.0", "end", "update", "ypixels")
        pixels = pixels[0] if isinstance(pixels, tuple) else pixels
        # Tk counts the space after each line as part of a line's height
        line = font.Font(font=self.cget("font")).metrics("linespace") + int(str(self.cget("spacing3")))
        lines = -(-(pixels or 1) // line)
        if int(self.cget("height")) != lines:
            self.configure(height=lines)


class ScrollArea(ttk.Frame):
    """A frame that scrolls vertically when its contents don't fit. Put widgets in .inside"""

    def __init__(self, parent, background, width=10):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, background=background, highlightthickness=0, borderwidth=0, width=width, height=10)
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inside = tk.Frame(self.canvas, background=background)
        self.window = self.canvas.create_window(0, 0, anchor="nw", window=self.inside)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas.bind("<Configure>", self._later)
        self.pending = None

    def watch(self):
        """Call after changing the contents, so the scroll range follows their height."""
        for child in self.inside.winfo_children():
            child.bind("<Configure>", self._later, add="+")
        self._later()

    def _later(self, _=None):
        if not self.pending:
            self.pending = self.after_idle(self._resize)

    def _resize(self):
        self.pending = None
        width, height, needed = self.canvas.winfo_width(), self.canvas.winfo_height(), self.inside.winfo_reqheight()
        self.canvas.itemconfigure(self.window, width=width, height=max(needed, height))
        self.canvas.configure(scrollregion=(0, 0, width, max(needed, height)))
        # The bar keeps its place once shown, so the contents don't jump back and forth
        if needed > height + 1:
            self.bar.grid(row=0, column=1, sticky="ns")
        elif needed < height - 40:
            self.bar.grid_remove()

    def scroll(self, units):
        if self.inside.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(units, "units")

    def show_widget(self, widget):
        """Scroll just enough to bring a widget into view."""
        top = widget.winfo_rooty() - self.inside.winfo_rooty()
        bottom, height = top + widget.winfo_height(), self.canvas.winfo_height()
        total = max(self.inside.winfo_height(), 1)
        view = self.canvas.canvasy(0)
        if top < view:
            self.canvas.yview_moveto(max(top - 30, 0) / total)
        elif bottom > view + height:
            self.canvas.yview_moveto((bottom - height + 12) / total)


class ChartView(tk.Canvas):
    """Draws a chart from charts.py at the size available, and names the nearest point under the pointer."""

    def __init__(self, parent, item, family, scale):
        self.item, self.family, self.scale = item, family, scale
        self.fixed = isinstance(item, charts.Interval)
        super().__init__(parent, background=SURFACE, highlightthickness=0, borderwidth=0, width=200, height=round((150 if self.fixed else 270) * scale))
        self.points, self.shown = [], None
        self.bind("<Configure>", lambda _: self.redraw())
        self.bind("<Motion>", self._hover)
        self.bind("<Leave>", lambda _: self._clear())

    def redraw(self):
        scale = self.scale
        width, height = self.winfo_width() / scale, self.winfo_height() / scale
        if width < 160 or height < 100:
            return
        drawing = charts.draw(self.item, width, height)
        self.delete("all")
        self.shown = None
        for kind, *shape in drawing.shapes:
            if kind == "line":
                points, color, line_width, dashed = shape
                self.create_line([(x * scale, y * scale) for x, y in points], fill=color, width=line_width * scale,
                                 dash=(6, 4) if dashed else None, joinstyle="round")
            elif kind == "polygon":
                points, color = shape
                self.create_polygon([(x * scale, y * scale) for x, y in points], fill=color, outline="")
            elif kind == "rect":
                self.create_rectangle(*(v * scale for v in shape[:4]), fill=shape[4], outline="")
            elif kind == "circle":
                x, y, r, color = shape
                self.create_oval(*(v * scale for v in (x - r, y - r, x + r, y + r)), fill=color, outline=SURFACE)
            else:
                x, y, words, anchor, size, color, bold, angle = shape
                # SVG text sits on its baseline. Canvas text is placed by its box.
                place = {"start": "sw", "middle": "s", "end": "se"}[anchor] if not angle else "center"
                self.create_text(x * scale, (y + (size * 0.28 if not angle else 0)) * scale, text=words, anchor=place, fill=color, angle=angle,
                                 font=(self.family, -round(size * scale), "bold" if bold else "normal"))
        self.points = [(x * scale, y * scale, words) for x, y, words in drawing.points]

    def _hover(self, event):
        if not self.points:
            return
        point = min(self.points, key=lambda p: (p[0] - event.x) ** 2 + 0.2 * (p[1] - event.y) ** 2)
        if abs(point[0] - event.x) > 40 * self.scale:
            self._clear()
        elif point is not self.shown:
            self._clear()
            self.shown = point
            x, y, words = point
            r = 5 * self.scale
            self.create_oval(x - r, y - r, x + r, y + r, outline=INK, width=2, tags="hover")
            left = x < self.winfo_width() / 2
            label = self.create_text(x + (12 if left else -12) * self.scale, max(y - 16 * self.scale, 14 * self.scale), text=words, fill=SURFACE,
                                     anchor="w" if left else "e", font=(self.family, -round(12 * self.scale)), tags="hover")
            x0, y0, x1, y1 = self.bbox(label)
            self.create_rectangle(x0 - 6, y0 - 4, x1 + 6, y1 + 4, fill=INK, outline="", tags="hover")
            self.tag_raise(label)

    def _clear(self):
        self.delete("hover")
        self.shown = None


# --- Window -----------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        if sys.platform == "win32":
            self.iconbitmap(default=str(ICONS / "icon.ico"))  # holds a drawing for each size Windows uses
        else:
            self.icon = tk.PhotoImage(file=ICONS / "icon.png")
            self.iconphoto(True, self.icon)
        self.scale = self.winfo_fpixels("1i") / 96
        self._style()
        self.tools = {name: run for tools in SECTIONS.values() for name, run in tools.items()}
        self.values = {name: {} for name in self.tools}  # what was entered in each tool
        self.details = {"project": "", "author": "", "notes": ""}
        self.page, self.current, self.waiting, self.form_shape = None, None, None, None
        self.widgets = {}
        self._menu()
        self._layout()
        self._shortcuts()
        width = min(round(1320 * self.scale), self.winfo_screenwidth() - 40)
        height = min(round(820 * self.scale), self.winfo_screenheight() - 90)
        self.geometry(f"{width}x{height}+{(self.winfo_screenwidth() - width) // 2}+{max((self.winfo_screenheight() - height) // 3, 0)}")
        self.minsize(round(900 * self.scale), round(560 * self.scale))
        self.open_tool(next(iter(self.tools)))

    # --- Appearance ---
    def _style(self):
        families = set(font.families(self))
        self.family = next((f for f in ("Segoe UI", "Helvetica Neue", "Noto Sans", "DejaVu Sans") if f in families), "TkDefaultFont")
        self.fonts = {name: font.Font(self, family=self.family, size=size, weight=weight, slant=slant) for name, size, weight, slant in [
            ("body", 10, "normal", "roman"), ("bold", 10, "bold", "roman"), ("italic", 10, "normal", "italic"), ("small", 9, "normal", "roman"),
            ("heading", 11, "bold", "roman"), ("title", 15, "bold", "roman"), ("answer", 14, "bold", "roman"), ("value", 14, "bold", "roman")]}
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            font.nametofont(name).configure(family=self.family, size=10)
        self.configure(background=BACK)
        self.option_add("*TCombobox*Listbox.font", self.fonts["body"])
        s = ttk.Style(self)
        s.theme_use("clam")
        px = lambda n: round(n * self.scale)
        s.configure(".", font=self.fonts["body"], background=BACK, foreground=INK, bordercolor=BORDER, lightcolor=BACK, darkcolor=BACK,
                    troughcolor=BACK, focuscolor=ACCENT, selectbackground=ACCENT, selectforeground=SURFACE)
        s.configure("Panel.TFrame", background=SURFACE)
        s.configure("Panel.TLabel", background=SURFACE)
        s.configure("Heading.TLabel", background=SURFACE, font=self.fonts["heading"])
        s.configure("Soft.TLabel", foreground=MUTED)
        s.configure("Error.TLabel", background=SURFACE, foreground=RED, font=self.fonts["small"])
        s.configure("Title.TLabel", font=self.fonts["title"])
        for kind in ("TEntry", "TSpinbox", "TCombobox"):
            s.configure(kind, fieldbackground=SURFACE, padding=px(4), lightcolor=SURFACE, darkcolor=SURFACE, bordercolor="#94A3B8", arrowsize=px(12), arrowcolor=MUTED)
            s.map(kind, bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)], fieldbackground=[("readonly", SURFACE)],
                  selectbackground=[("readonly", SURFACE)], selectforeground=[("readonly", INK)])
            s.configure("Bad." + kind, bordercolor=RED, lightcolor=RED, darkcolor=RED)
            s.map("Bad." + kind, bordercolor=[("focus", RED)], lightcolor=[("focus", RED)])
        s.configure("TButton", padding=(px(12), px(6)), background=SURFACE, bordercolor=BORDER, lightcolor=SURFACE, darkcolor=SURFACE)
        s.map("TButton", background=[("disabled", BACK), ("active", ACCENT_SOFT)], foreground=[("disabled", "#94A3B8")], bordercolor=[("focus", ACCENT)])
        s.configure("Accent.TButton", background=ACCENT, foreground=SURFACE, bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT)
        s.map("Accent.TButton", background=[("disabled", "#A5B4FC"), ("active", ACCENT_DARK)], foreground=[("disabled", SURFACE)], bordercolor=[("focus", INK)])
        self.marks = {(shape, on): mark_image(self, shape, on, px(16)) for shape in ("Radiobutton", "Checkbutton") for on in (False, True)}
        for shape in ("Radiobutton", "Checkbutton"):
            s.element_create(shape + ".mark", "image", self.marks[shape, False], ("selected", self.marks[shape, True]), sticky="w")
            s.layout(f"Panel.T{shape}", [(f"{shape}.focus", {"sticky": "nswe", "children": [
                (shape + ".mark", {"side": "left", "sticky": ""}), (shape + ".label", {"side": "left", "sticky": "nswe"})]})])
            s.configure(f"Panel.T{shape}", background=SURFACE, padding=px(2))
            s.map(f"Panel.T{shape}", foreground=[("active", ACCENT)])
        s.configure("TNotebook", background=BACK, borderwidth=0, tabmargins=(0, 0, 0, 0))
        s.configure("TNotebook.Tab", padding=(px(16), px(7)), background=BACK, foreground=MUTED, lightcolor=BACK, bordercolor=BORDER)
        s.map("TNotebook.Tab", background=[("selected", SURFACE)], foreground=[("selected", ACCENT)], lightcolor=[("selected", SURFACE)], expand=[("selected", (0, 0, 0, 0))],
              padding=[("selected", (px(16), px(7)))])
        s.configure("Nav.Treeview", background=NAV, fieldbackground=NAV, foreground=INK, borderwidth=0, rowheight=px(26), indent=px(10))
        s.map("Nav.Treeview", background=[("selected", ACCENT)], foreground=[("selected", SURFACE)])
        s.layout("Nav.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure("Data.Treeview", background=SURFACE, fieldbackground=SURFACE, rowheight=px(25), bordercolor=BORDER)
        s.configure("Data.Treeview.Heading", background=BACK, foreground=INK, font=self.fonts["bold"], padding=px(4), relief="flat")
        s.configure("TPanedwindow", background=BACK)
        s.configure("Sash", sashthickness=px(6), gripcount=0)
        s.configure("TScrollbar", background=BORDER, bordercolor=BACK, arrowcolor=MUTED, gripcount=0)

    def _menu(self):
        self.option_add("*tearOff", False)
        bar = tk.Menu(self)
        file = tk.Menu(bar)
        file.add_command(label="Save report...", accelerator="Ctrl+S", command=self.save_report)
        file.add_command(label="Open report in browser", accelerator="Ctrl+P", command=self.preview_report)
        file.add_command(label="Report details...", command=self.edit_details)
        file.add_separator()
        file.add_command(label="Exit", command=self.destroy)
        edit = tk.Menu(bar)
        edit.add_command(label="Copy results", accelerator="Ctrl+Shift+C", command=self.copy_results)
        edit.add_command(label="Reset inputs", accelerator="Ctrl+R", command=self.reset)
        tools = tk.Menu(bar)
        for section, items in SECTIONS.items():
            sub = tk.Menu(tools)
            for number, name in enumerate(items, 1):
                keys = {"accelerator": f"Ctrl+{number}"} if section == "Common tests" else {}
                sub.add_command(label=name, command=lambda n=name: self.open_tool(n), **keys)
            tools.add_cascade(label=section, menu=sub)
        help_menu = tk.Menu(bar)
        help_menu.add_command(label="About this test", accelerator="F1", command=self.show_guide)
        help_menu.add_command(label=f"About {APP_NAME}", command=lambda: messagebox.showinfo(
            APP_NAME, "Sample sizes, hypothesis tests, intervals and acceptance plans.\n\nResults update as you type.", parent=self))
        for label, menu in (("File", file), ("Edit", edit), ("Tools", tools), ("Help", help_menu)):
            bar.add_cascade(label=label, menu=menu)
        self.configure(menu=bar)
        self.menus = {"File": file, "Edit": edit}

    def _layout(self):
        px = lambda n: round(n * self.scale)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        # Navigation
        nav = tk.Frame(self, background=NAV)
        nav.grid(row=0, column=0, sticky="ns")
        tk.Label(nav, text="Sampling Design", background=NAV, foreground=ACCENT_DARK, font=self.fonts["title"], anchor="w").pack(fill="x", padx=px(14), pady=(px(14), px(8)))
        self.nav = ttk.Treeview(nav, show="tree", style="Nav.Treeview", selectmode="browse")
        names = [name for tools in SECTIONS.values() for name in tools]
        self.nav.column("#0", width=max(self.fonts["body"].measure(name) for name in names) + px(50))
        self.nav.pack(fill="both", expand=True, padx=(px(4), 0))
        self.nav.tag_configure("section", foreground=ACCENT_DARK, font=self.fonts["bold"])
        for section, tools in SECTIONS.items():
            self.nav.insert("", "end", iid="section:" + section, text=section, open=True, tags="section")
            for name in tools:
                self.nav.insert("section:" + section, "end", iid=name, text=name)
        self.nav.bind("<<TreeviewSelect>>", self._navigate)
        # Header
        main = ttk.Frame(self, padding=(px(16), px(12), px(16), px(6)))
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        header = ttk.Frame(main)
        header.grid(row=0, column=0, sticky="ew", pady=(0, px(10)))
        header.columnconfigure(0, weight=1)
        self.title_label = ttk.Label(header, style="Title.TLabel")
        self.title_label.grid(row=0, column=0, sticky="w")
        self.caption_label = ttk.Label(header, style="Soft.TLabel", justify="left")
        self.caption_label.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.caption_label.configure(wraplength=800)
        wrap_to_width(self.caption_label, 200)
        buttons = ttk.Frame(header)
        buttons.grid(row=0, column=1, sticky="e")
        self.copy_button = ttk.Button(buttons, text="Copy results", command=self.copy_results)
        self.open_button = ttk.Button(buttons, text="Open report", command=self.preview_report)
        self.save_button = ttk.Button(buttons, text="Save report...", style="Accent.TButton", command=self.save_report)
        for button in (self.copy_button, self.open_button, self.save_button):
            button.pack(side="left", padx=(px(8), 0))
        # Inputs beside results
        panes = ttk.Panedwindow(main, orient="horizontal")
        panes.grid(row=1, column=0, sticky="nsew")
        left = tk.Frame(panes, background=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        top = tk.Frame(left, background=SURFACE)
        top.pack(fill="x", padx=px(14), pady=(px(10), px(4)))
        ttk.Label(top, text="Inputs", style="Heading.TLabel").pack(side="left")
        ttk.Button(top, text="Reset", command=self.reset).pack(side="right")
        self.form = ScrollArea(left, SURFACE, px(335))
        self.form.pack(fill="both", expand=True, padx=(px(14), px(4)), pady=(0, px(8)))
        self.form.inside.columnconfigure(0, weight=1)
        panes.add(left, weight=0)
        self.tabs = ttk.Notebook(panes)
        self.results = ScrollArea(self.tabs, SURFACE)
        self.results.inside.columnconfigure(0, weight=1)
        self.tabs.add(self.results, text="Results")
        self.guide = self._text_tab("Guide")
        self.method = self._text_tab("Method")
        panes.add(self.tabs, weight=1)
        # Status bar
        self.status = ttk.Label(self, style="Soft.TLabel", padding=(px(16), px(4)), font=self.fonts["small"])
        self.status.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.bind_all("<MouseWheel>", lambda e: self._wheel(e, -1 if e.delta > 0 else 1))
        self.bind_all("<Button-4>", lambda e: self._wheel(e, -1))
        self.bind_all("<Button-5>", lambda e: self._wheel(e, 1))
        # The wheel should scroll the page, not change a value under the pointer
        for kind in ("TCombobox", "TSpinbox"):
            for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                self.unbind_class(kind, event)

    def _text_tab(self, title):
        frame = ttk.Frame(self.tabs, style="Panel.TFrame")
        box = RichText(frame, self.fonts)
        bar = ttk.Scrollbar(frame, orient="vertical", command=box.yview)
        box.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        box.pack(side="left", fill="both", expand=True)
        self.tabs.add(frame, text=title)
        return box

    def _shortcuts(self):
        for keys, action in {"<Control-s>": self.save_report, "<Control-p>": self.preview_report, "<Control-r>": self.reset,
                             "<Control-Shift-C>": self.copy_results, "<F1>": self.show_guide}.items():
            self.bind(keys, lambda _, a=action: (a(), "break")[1])
        for number, name in enumerate(common_tests.PAGES, 1):
            self.bind(f"<Control-Key-{number}>", lambda _, n=name: self.open_tool(n))

    def _wheel(self, event, direction):
        widget = event.widget
        if isinstance(widget, tk.Text) and not getattr(widget, "fit", False):
            return  # text boxes scroll themselves
        while widget is not None and not isinstance(widget, str):
            if isinstance(widget, ScrollArea):
                return widget.scroll(direction * 2)
            widget = widget.master

    # --- Running a tool ---
    def _navigate(self, _):
        chosen = self.nav.selection()
        if chosen and chosen[0] in self.tools and chosen[0] != self.current:
            self.open_tool(chosen[0])

    def open_tool(self, name):
        if self.waiting:  # finish a change made just before switching
            self.after_cancel(self.waiting)
            self.waiting = None
        self.current, self.form_shape = name, None
        self.nav.see(self.nav.parent(name))
        self.nav.see(name)
        self.nav.selection_set(name)
        self.nav.focus(name)
        self.tabs.select(0)
        self.run()
        self.form.canvas.yview_moveto(0)
        self.results.canvas.yview_moveto(0)

    def change(self, key, value, wait=False):
        """Store an input and recalculate, after a short pause while typing."""
        self.values[self.current][key] = value
        if self.waiting:
            self.after_cancel(self.waiting)
        self.waiting = self.after(DELAY if wait else 1, self.run)

    def run(self):
        self.waiting = None
        try:
            self.page = Page(self.tools[self.current], self.values[self.current])
        except (ValueError, ArithmeticError) as error:
            self._message("error", f"These inputs can't be calculated: {error}")
            self._allow_report(False)
            return
        self.title_label.configure(text=self.page.title)
        self.caption_label.configure(text=self.page.caption_text)
        shape = [f.shape() for f in self.page.fields] + [c for c in self.page.cards if c[0] == "left"]
        if shape != self.form_shape:
            self._build_form()
            self.form_shape = shape
        self._show_errors()
        self._show_results()
        self._show_text()

    def reset(self):
        self.values[self.current].clear()
        self.form_shape = None
        self.run()
        self.say("Inputs reset to their starting values.")

    def say(self, words):
        self.status.configure(text=words)

    # --- Inputs ---
    def _build_form(self):
        focus = next((key for key, (w, *_) in self.widgets.items() if w is self.focus_get()), None)
        for child in self.form.inside.winfo_children():
            child.destroy()
        self.widgets = {}
        px = lambda n: round(n * self.scale)
        for row, item in enumerate(self.page.fields):
            frame = tk.Frame(self.form.inside, background=SURFACE)
            frame.grid(row=row, column=0, sticky="ew", pady=(0, px(7)), padx=(0, px(8)))
            frame.columnconfigure(0, weight=1)
            if item.kind == "heading":
                ttk.Label(frame, text=item.label, style="Heading.TLabel", wraplength=px(330)).grid(sticky="w", pady=(px(8), 0))
                continue
            widget = getattr(self, "_add_" + ("number" if item.kind == "integer" else item.kind))(frame, item)
            error = ttk.Label(frame, style="Error.TLabel", wraplength=px(310))
            note = ttk.Label(frame, style="Panel.TLabel", foreground=MUTED, font=self.fonts["small"], wraplength=px(310))
            self.widgets[item.key] = (widget, error, note)
            hint = " ".join(x for x in (item.help, f"Allowed: {item.limits()}." if item.limits() else "") if x)
            for part in [widget, *widget.winfo_children()]:
                part.bind("<FocusIn>", lambda _, h=hint, w=frame: (self.say(h), self.form.show_widget(w)), add="+")
            for part in [frame, *frame.winfo_children(), *widget.winfo_children()]:
                part.bind("<Enter>", lambda _, h=hint: self.say(h), add="+")
        for _, title, words in (c for c in self.page.cards if c[0] == "left"):
            self._card(self.form.inside, title, words).grid(row=len(self.page.fields) + 1, column=0, sticky="ew", padx=(0, px(8)), pady=px(6))
        self.form.watch()
        if focus in self.widgets:
            self.widgets[focus][0].focus_set()

    def _label(self, frame, item, **place):
        label = ttk.Label(frame, text=item.label, style="Panel.TLabel", wraplength=round(205 * self.scale), justify="left")
        label.grid(row=0, column=0, sticky="w", **place)

    def _add_number(self, frame, item):
        self._label(frame, item)
        text = tk.StringVar(value=item.text)
        low = item.low if item.low is not None else -1e12
        step = item.step or (1 if item.kind == "integer" else 0.01 if item.high is not None and item.high <= 1 else 1)

        def nudge(way):
            try:
                value = float(text.get().replace(",", "")) + way * step
            except ValueError:
                return "break"
            value = min(max(value, low), item.high if item.high is not None else 1e12)
            text.set(f"{round(value)}" if item.kind == "integer" else f"{value:.10g}")
            return "break"
        box = ttk.Spinbox(frame, textvariable=text, width=11, justify="right")
        box.grid(row=0, column=1, sticky="e")
        # The arrows step from any typed value, and stay within the limits
        box.bind("<<Increment>>", lambda _: nudge(1))
        box.bind("<<Decrement>>", lambda _: nudge(-1))
        text.trace_add("write", lambda *_: self.change(item.key, text.get().strip(), wait=True))
        box.variable = text
        return box

    def _add_choice(self, frame, item):
        choice = tk.StringVar(value=item.value)
        changed = lambda *_: self.change(item.key, choice.get())
        short = sum(len(o) + 5 for o in item.options)
        if short <= 40:  # A few short options are quickest to use side by side
            label = ttk.Label(frame, text=item.label, style="Panel.TLabel")
            label.grid(row=0, column=0, sticky="w")
            widget = tk.Frame(frame, background=SURFACE)
            widget.grid(row=1, column=0, columnspan=2, sticky="w")
            for option in item.options:
                ttk.Radiobutton(widget, text=option, value=option, variable=choice, command=changed, style="Panel.TRadiobutton").pack(
                    side="left", padx=(0, round(12 * self.scale)))
        else:
            ttk.Label(frame, text=item.label, style="Panel.TLabel").grid(row=0, column=0, sticky="w")
            widget = ttk.Combobox(frame, textvariable=choice, values=item.options, state="readonly", height=12)
            widget.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(round(2 * self.scale), 0))
            widget.bind("<<ComboboxSelected>>", lambda _: (widget.selection_clear(), changed()))
        widget.variable = choice
        return widget

    def _add_check(self, frame, item):
        on = tk.BooleanVar(value=item.value)
        widget = ttk.Checkbutton(frame, text=item.label, variable=on, style="Panel.TCheckbutton", command=lambda: self.change(item.key, on.get()))
        widget.grid(row=0, column=0, columnspan=2, sticky="w")
        widget.variable = on
        return widget

    def _add_text(self, frame, item):
        ttk.Label(frame, text=item.label, style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        box = tk.Text(frame, height=6, width=20, wrap="word", font=self.fonts["body"], relief="flat", highlightthickness=1, highlightbackground="#94A3B8",
                      highlightcolor=ACCENT, padx=6, pady=4, undo=True, background=SURFACE, foreground=INK, insertbackground=INK)
        box.insert("1.0", item.value)
        box.edit_modified(False)
        box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 0))

        def modified(_):
            if box.edit_modified():
                box.edit_modified(False)
                self.change(item.key, box.get("1.0", "end-1c"), wait=True)
        box.bind("<<Modified>>", modified)
        box.bind("<Tab>", lambda _: (box.tk_focusNext().focus_set(), "break")[1])
        return box

    def _add_table(self, frame, item):
        head = tk.Frame(frame, background=SURFACE)
        head.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(head, text=item.label, style="Heading.TLabel").pack(side="left")
        grid = tk.Frame(frame, background=SURFACE)
        grid.grid(row=1, column=0, columnspan=2, sticky="ew")
        offset = 1 if item.row_names else 0
        for c, name in enumerate(item.columns, offset):
            ttk.Label(grid, text=name, style="Panel.TLabel", foreground=MUTED).grid(row=0, column=c, sticky="w", padx=2)
            grid.columnconfigure(c, weight=1, uniform="cells" if c > offset or offset else "")
        cells = []

        def store():
            self.change(item.key, [[v.get() for v in row] for row in cells], wait=True)

        def add_row(values):
            r = len(cells) + 1
            if offset:
                names = item.row_names
                ttk.Label(grid, text=names[r - 1] if r <= len(names) else f"Row {r}", style="Panel.TLabel").grid(row=r, column=0, sticky="w", padx=(0, 6))
            row = []
            for c, value in enumerate(values):
                text = tk.StringVar(value=value)
                entry = ttk.Entry(grid, textvariable=text, width=7 if c or offset else 11, justify="left" if not c and not offset else "right")
                entry.grid(row=r, column=c + offset, sticky="ew", padx=1, pady=1)
                entry.bind("<<Paste>>", lambda e, i=r - 1, j=c: paste(i, j))
                text.trace_add("write", lambda *_: store())
                row.append(text)
            cells.append(row)

        def paste(i, j):
            """Fill the table from cells copied in a spreadsheet."""
            try:
                block = [line.split("\t") for line in self.clipboard_get().rstrip("\n").splitlines()]
            except tk.TclError:
                return None
            if len(block) < 2 and len(block[0] if block else []) < 2:
                return None  # a single value pastes as usual
            for a, line in enumerate(block):
                if i + a >= len(cells):
                    add_row([""] * len(item.columns))
                for b, value in enumerate(line[:len(item.columns) - j]):
                    cells[i + a][j + b].set(value.strip())
            return "break"

        for values in item.value:
            add_row(values)
        ttk.Button(head, text="Add row", command=lambda: (add_row([""] * len(item.columns)), store())).pack(side="right", pady=(0, 4))
        ttk.Label(frame, text="Clear a row to leave it out. You can paste cells from a spreadsheet.", style="Panel.TLabel", foreground=MUTED,
                  font=self.fonts["small"], wraplength=round(320 * self.scale)).grid(row=4, column=0, columnspan=2, sticky="w")
        grid.cells = cells
        return grid

    def _show_errors(self):
        for item in self.page.fields:
            if item.kind == "heading":
                continue
            widget, label, note = self.widgets[item.key]
            note.configure(text=item.note)
            if item.note:
                note.grid(row=3, column=0, columnspan=2, sticky="w")
            else:
                note.grid_remove()
            if item.kind in ("integer", "number"):
                widget.configure(style="Bad.TSpinbox" if item.error else "TSpinbox")
            if item.error:
                label.configure(text=item.error)
                label.grid(row=2, column=0, columnspan=2, sticky="w")
            else:
                label.grid_remove()

    # --- Results ---
    def _card(self, parent, title, words):
        frame = tk.Frame(parent, background="#F59E0B")
        box = RichText(frame, self.fonts, fit=True, background="#FFFBEB")
        box.show([(title + "\n", ("title",))] + html_runs(words))
        box.pack(fill="x", padx=(round(4 * self.scale), 0))
        return frame

    def _banner(self, parent, headline, detail, variant):
        back, ink = report.VARIANTS[variant]
        px = lambda n: round(n * self.scale)
        frame = tk.Frame(parent, background=ink)
        inside = tk.Frame(frame, background=back)
        inside.pack(fill="x", padx=(px(5), 0))
        for words, face, color, pad in ((headline, "answer", ink, (px(10), 0)), (detail, "body", INK, (px(2), px(10)))):
            if words:
                label = tk.Label(inside, text=words, background=back, foreground=color, font=self.fonts[face], justify="left", anchor="w")
                label.pack(fill="x", padx=px(14), pady=pad)
                wrap_to_width(label)
        return frame

    def _message(self, kind, words):
        for child in self.results.inside.winfo_children():
            child.destroy()
        self._banner(self.results.inside, "Check the inputs", words, "danger" if kind == "error" else "warning").grid(sticky="ew", padx=16, pady=14)
        self.results.watch()

    def _allow_report(self, allowed):
        state = "normal" if allowed else "disabled"
        for button in (self.copy_button, self.open_button, self.save_button):
            button.configure(state=state)
        for menu, labels in ((self.menus["File"], ("Save report...", "Open report in browser")), (self.menus["Edit"], ("Copy results",))):
            for label in labels:
                menu.entryconfigure(label, state=state)
        self.can_report = allowed

    def _show_results(self):
        page, r = self.page, self.page.report
        if page.has_errors:
            self._message("info", "Correct the highlighted input to see the results.")
            return self._allow_report(False)
        self._allow_report(bool(r["answer"] or r["results"]))
        px = lambda n: round(n * self.scale)
        parent = self.results.inside
        old = parent.winfo_children()
        blocks = []
        if r["answer"]:
            blocks.append(self._banner(parent, *r["answer"]))
        for kind, words in page.messages:
            if kind == "note":
                blocks.append(self._wrapped(parent, words))
            else:
                blocks.append(self._banner(parent, "Check the inputs", words, "danger" if kind == "error" else "warning"))
        for words in r["warnings"]:
            blocks.append(self._banner(parent, "", "⚠  " + words, "warning"))
        if r["results"]:
            blocks.append(self._figures(parent, r["results"]))
        for item in r["intervals"] + r["charts"]:
            blocks.append(self._chart(parent, item))
        for _, title, words in (c for c in page.cards if c[0] == "right"):
            blocks.append(self._card(parent, title, words))
        for table in r["result_tables"]:
            blocks.append(self._table(parent, *table))
        # The new blocks are ready before the old ones go, so the window doesn't flicker
        for child in old:
            child.destroy()
        chart_row = next((i for i, b in enumerate(blocks) if getattr(b, "grows", False)), None)
        for row in range(parent.grid_size()[1]):
            parent.rowconfigure(row, weight=0)
        for row, block in enumerate(blocks):
            parent.rowconfigure(row, weight=int(row == chart_row))
            block.grid(row=row, column=0, sticky="nsew" if row == chart_row else "new", padx=px(16), pady=(px(14) if not row else 0, px(10)))
        self.results.watch()

    def _wrapped(self, parent, words):
        label = tk.Label(parent, text=words, background=SURFACE, foreground=MUTED, font=self.fonts["body"], justify="left", anchor="w")
        return wrap_to_width(label)

    def _figures(self, parent, results):
        """The numbers, in a compact grid."""
        px = lambda n: round(n * self.scale)
        frame = tk.Frame(parent, background=SURFACE)
        across = 3 if len(results) % 3 == 0 and all(len(v) < 9 for _, v, _ in results) else 2 if len(results) > 1 else 1
        for i in range(across):
            frame.columnconfigure(i, weight=1, uniform="figures")
        for i, (name, value, meaning) in enumerate(results):
            cell = tk.Frame(frame, background=SURFACE, highlightbackground=BORDER, highlightthickness=1)
            last = i == len(results) - 1
            cell.grid(row=i // across, column=i % across, columnspan=across - i % across if last else 1, sticky="nsew",
                      padx=(0 if i % across == 0 else px(4), 0 if (i + 1) % across == 0 or last else px(4)), pady=(0, px(8)))
            for words, face, color, pad in ((name, "small", MUTED, (px(7), 0)), (value, "value", INK, 0), (meaning, "small", MUTED, (0, px(7)))):
                label = tk.Label(cell, text=words, background=SURFACE, foreground=color, font=self.fonts[face], anchor="w", justify="left")
                if words or pad:
                    label.pack(fill="x", padx=px(10), pady=pad)
                wrap_to_width(label)
        return frame

    def _chart(self, parent, item):
        frame = tk.Frame(parent, background=SURFACE)
        head = tk.Frame(frame, background=SURFACE)
        head.pack(fill="x")
        tk.Label(head, text=item.title, background=SURFACE, foreground=INK, font=self.fonts["bold"], anchor="w").pack(side="left")
        if getattr(item, "legend", False):
            for s in reversed([s for s in item.series if s.name]):
                tk.Label(head, text=s.name, background=SURFACE, foreground=MUTED, font=self.fonts["small"]).pack(side="right", padx=(3, 10))
                key = tk.Canvas(head, width=22, height=8, background=SURFACE, highlightthickness=0)
                key.create_line(0, 4, 22, 4, fill=s.color, width=3, dash=(5, 3) if s.dashed else None)
                key.pack(side="right")
        ChartView(frame, item, self.family, self.scale).pack(fill="both", expand=True)
        frame.grows = isinstance(item, charts.Chart)  # takes any height left over
        return frame

    def _table(self, parent, title, columns, rows):
        frame = tk.Frame(parent, background=SURFACE)
        tk.Label(frame, text=title, background=SURFACE, foreground=INK, font=self.fonts["bold"], anchor="w").pack(fill="x", pady=(0, 4))
        view = ttk.Treeview(frame, columns=list(range(len(columns))), show="headings", height=len(rows), style="Data.Treeview", selectmode="none", takefocus=0)
        for i, name in enumerate(columns):
            view.heading(i, text=name, anchor="w")
            needed = max(self.fonts["bold"].measure(name), *(self.fonts["body"].measure(str(row[i])) for row in rows))
            view.column(i, anchor="w", width=needed + round(20 * self.scale))
        for row in rows:
            view.insert("", "end", values=[str(c) for c in row])
        view.pack(fill="x")
        return frame

    def _show_text(self):
        page, r = self.page, self.page.report
        runs = markdown_runs(page.guide) if page.guide else []
        for title, words in page.reading:
            runs += [(title + "\n", ("title",))] + html_runs(words)
        self._fill(self.guide, runs)
        runs = [("Method\n", ("title",))] + [(m + "\n", ("body",)) for m in r["method"]] + [("Assumptions\n", ("title",))]
        runs += [("•  " + a + "\n", ("bullet",)) for a in r["assumptions"]]
        self._fill(self.method, runs)
        self.tabs.tab(2, state="normal" if r["method"] else "hidden")

    @staticmethod
    def _fill(box, runs):
        if getattr(box, "runs", None) != runs:  # keep the reading position when nothing changed
            box.runs = runs
            box.show(runs)

    # --- Actions ---
    def show_guide(self):
        self.tabs.select(1)
        self.guide.focus_set()

    def _ready(self):
        """Finish any change still waiting, so a report never shows old results."""
        if self.waiting:
            self.after_cancel(self.waiting)
            self.run()
        if not self.can_report:
            self.say("There are no results to report yet. Check the inputs.")
        return self.can_report

    def copy_results(self):
        if self._ready():
            self.clipboard_clear()
            self.clipboard_append(self.page.as_text())
            self.say("Results copied. You can paste them into a document or spreadsheet.")

    def _report(self):
        return report.build(self.current, self.page.report, **self.details)

    def save_report(self):
        if not self._ready():
            return
        name = "_".join("".join(c if c.isalnum() else " " for c in self.current.lower()).split())
        path = filedialog.asksaveasfilename(parent=self, title="Save report", defaultextension=".html", initialfile=f"sampling_report_{name}.html",
                                            filetypes=[("Web page", "*.html")])
        if not path:
            return
        try:
            Path(path).write_text(self._report(), encoding="utf-8")
        except OSError as error:
            messagebox.showerror("Save report", f"The report wasn't saved.\n\n{error}", parent=self)
            return
        self.say(f"Report saved to {path}")

    def preview_report(self):
        if self._ready():
            path = Path(tempfile.gettempdir()) / "sampling_report_preview.html"
            path.write_text(self._report(), encoding="utf-8")
            webbrowser.open(path.as_uri())
            self.say("Report opened in your browser, where you can print it or save it as a PDF.")

    def edit_details(self):
        window = tk.Toplevel(self, background=BACK, padx=16, pady=14)
        window.title("Report details")
        window.transient(self)
        window.columnconfigure(1, weight=1)
        entries = {}
        for row, (key, label) in enumerate((("project", "Project"), ("author", "Prepared by"))):
            ttk.Label(window, text=label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 10))
            entries[key] = ttk.Entry(window, width=44)
            entries[key].insert(0, self.details[key])
            entries[key].grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Label(window, text="Notes").grid(row=2, column=0, sticky="nw", pady=4)
        notes = tk.Text(window, width=44, height=6, font=self.fonts["body"], wrap="word", relief="flat", highlightthickness=1, highlightbackground="#94A3B8", highlightcolor=ACCENT)
        notes.insert("1.0", self.details["notes"])
        notes.grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(window, text="These appear on every report until you close the app. All are optional.", style="Soft.TLabel").grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 10))

        def keep():
            self.details = {**{key: entry.get().strip() for key, entry in entries.items()}, "notes": notes.get("1.0", "end").strip()}
            window.destroy()
            self.say("Report details updated.")
        buttons = ttk.Frame(window)
        buttons.grid(row=4, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="OK", style="Accent.TButton", command=keep).pack(side="left")
        window.bind("<Escape>", lambda _: window.destroy())
        entries["project"].focus_set()
        window.wait_visibility()
        window.grab_set()
        self.details_window = window


def self_test(path):
    """Open every tool and write its result to a file. Checks that a packaged copy is complete."""
    lines, failed = [], False
    app = App()

    def broken(*problem):
        raise problem[1]
    app.report_callback_exception = broken
    for name in app.tools:
        try:
            app.open_tool(name)
            app.update()
            answer = app.page.report["answer"][0]
            page = report.build(name, app.page.report)
            assert app.can_report and answer and "</html>" in page
            lines.append(f"ok      {name}: {answer}")
        except Exception as error:  # report every tool, not only the first that fails
            failed = True
            lines.append(f"FAILED  {name}: {error!r}")
    app.destroy()
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return int(failed)


def main():
    if sys.platform == "win32":  # sharp text on high-resolution screens
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
        # Gives the app its own taskbar button and icon instead of Python's
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SamplingStatisticsExplorer")
    if sys.argv[1:2] == ["--self-test"]:
        sys.exit(self_test(sys.argv[2]))
    App().mainloop()


if __name__ == "__main__":
    main()
