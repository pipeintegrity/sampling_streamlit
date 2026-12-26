"""The downloadable report: one self-contained HTML page that works offline and prints cleanly.

Charts are drawn as SVG from the same Plotly figures shown in the app, so the file needs no
JavaScript library and the charts stay sharp in print.
"""
import html
import math
import re
from datetime import datetime

import numpy as np
import pandas as pd

INK, MUTED, GRID, LINE = "#0F172A", "#475569", "#E2E8F0", "#4F46E5"
VARIANTS = {
    "default": ("#EEF2FF", "#3730A3"),
    "warning": ("#FFFBEB", "#92400E"),
    "danger": ("#FFF1F2", "#BE123C"),
    "success": ("#ECFDF5", "#047857"),
}
WIDTH, HEIGHT = 720, 300
LEFT, RIGHT, TOP, BOTTOM = 68, 20, 16, 52

STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#F1F5F9;color:#0F172A;font:14px/1.55 'Segoe UI',Helvetica,Arial,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}
main{max-width:860px;margin:28px auto;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 1px 4px rgba(15,23,42,.15)}
header{background:linear-gradient(135deg,#4338CA,#1E1B4B);color:#fff;padding:26px 36px}
header .kind{font-size:12px;color:#C7D2FE;margin:0}
h1{font-size:25px;line-height:1.25;margin:4px 0 0}
.details{display:flex;flex-wrap:wrap;gap:6px 32px;margin:16px 0 0;font-size:13px}
.details dt{color:#C7D2FE;font-size:11.5px}.details dd{margin:0;overflow-wrap:anywhere}
.content{padding:26px 36px 30px}
section{margin-top:28px}section:first-child{margin-top:0}
h2{font-size:16px;margin:0 0 10px;padding-bottom:5px;border-bottom:2px solid #E2E8F0;break-after:avoid}
h3{font-size:13.5px;margin:16px 0 6px;break-after:avoid}
p{margin:0 0 8px}ul{margin:0;padding-left:20px}li{margin-bottom:4px}
.answer{border-left:6px solid;border-radius:8px;padding:16px 20px;break-inside:avoid}
.answer strong{display:block;font-size:21px;line-height:1.3}.answer p{margin:6px 0 0;font-size:14.5px;color:#334155}
.caution{background:#FFFBEB;border:1px solid #FDE68A;border-radius:8px;padding:12px 18px;margin-top:14px;break-inside:avoid}
.caution b{color:#92400E}.caution ul{margin-top:4px}
.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}
.card{border:1px solid #CBD5E1;border-radius:8px;padding:12px 16px;break-inside:avoid}
.card:last-child:nth-child(odd){grid-column:1/-1}
.card .name{font-size:12.5px;color:#475569}.card .value{font-size:21px;font-weight:700;overflow-wrap:anywhere}
.card .meaning{font-size:12.5px;color:#475569;margin:2px 0 0}
.inputs{display:grid;grid-template-columns:repeat(2,1fr);column-gap:32px;margin:0}
.inputs div{display:flex;justify-content:space-between;gap:16px;padding:6px 0;border-bottom:1px solid #E2E8F0;break-inside:avoid}
.inputs dt{color:#475569}.inputs dd{margin:0;font-weight:600;text-align:right;overflow-wrap:anywhere}
.inputs .wide{grid-column:1/-1;display:block}.inputs .wide dd{text-align:left}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th{background:#F1F5F9;color:#334155}th,td{text-align:left;padding:7px 12px;border-bottom:1px solid #E2E8F0;overflow-wrap:anywhere}
tr,.keep{break-inside:avoid}
figure{margin:0 0 14px;break-inside:avoid}figcaption{font-weight:600;font-size:13.5px;margin-bottom:4px}
svg{display:block;width:100%;height:auto}
.legend{display:flex;gap:20px;font-size:12.5px;color:#334155}.legend i{display:inline-block;width:20px;border-top:3px solid;margin-right:6px;vertical-align:middle}
.notes{white-space:pre-wrap;overflow-wrap:anywhere}
footer{margin-top:28px;padding-top:10px;border-top:1px solid #E2E8F0;font-size:12px;color:#475569}
.print{float:right;margin:0 0 8px 16px;background:#fff;color:#3730A3;border:0;border-radius:8px;padding:10px 16px;font:600 13px 'Segoe UI',Arial,sans-serif;cursor:pointer}
@media(max-width:640px){.cards,.inputs{grid-template-columns:1fr}.content,header{padding-left:20px;padding-right:20px}}
@page{margin:14mm;@bottom-right{content:"Page " counter(page) " of " counter(pages);font:9pt Arial,sans-serif;color:#475569}}
@media print{body{background:#fff;font-size:12.5px}main{margin:0;max-width:none;box-shadow:none;border-radius:0;overflow:visible}
header{border-radius:8px}.content{padding:22px 0 0}.print{display:none}
.cards,.inputs{grid-template-columns:repeat(2,1fr)}}
"""


def text(value):
    """Escape a value and drop any tags or bold marks used on screen."""
    if isinstance(value, float):
        value = f"{value:.10g}"
    return html.escape(html.unescape(re.sub(r"<[^>]+>", "", str(value)))).replace("**", "")


# --- Charts -----------------------------------------------------------------
def ticks(low, high, count=6):
    """Round tick values inside a range."""
    raw = (high - low) / count
    size = 10 ** math.floor(math.log10(raw))
    step = next(m * size for m in (1, 2, 2.5, 5, 10) if m * size >= raw * 0.999)
    first = math.ceil(low / step - 1e-9)
    return [round(i * step, 12) for i in range(first, math.floor(high / step + 1e-9) + 1)]


def _label(value, tickformat):
    return f"{value * 100:g}%" if tickformat and tickformat.endswith("%") else f"{value:,.10g}"


def _line(x1, y1, x2, y2, color, width=1.0, dash=""):
    dash = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"{dash}/>'


def _write(x, y, words, anchor="middle", size=12.5, color=MUTED, extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" fill="{color}"{extra}>{text(words)}</text>'


def _dash(style):
    return "6 5" if style and style != "solid" else ""


def _svg(parts, label, height=HEIGHT):
    return (f'<svg viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{text(label)}" '
            f'font-family="Segoe UI,Helvetica,Arial,sans-serif">{"".join(parts)}</svg>')


def _span(values, given, pad):
    if given:
        return float(given[0]), float(given[1])
    values = np.concatenate([np.asarray(v, float) for v in values])
    values = values[np.isfinite(values)]
    low, high = float(values.min()), float(values.max())
    if low == high:
        low, high = low - 0.5, high + 0.5
    return low, high + pad * (high - low)


def figure_svg(fig):
    """Draw the lines, bars, markers, shading and reference lines of a Plotly figure."""
    layout, traces = fig.layout, fig.data
    bars = any(t.type == "bar" for t in traces)
    x_low, x_high = _span([t.x for t in traces], layout.xaxis.range, 0)
    if bars:
        x_low, x_high = x_low - 0.6, x_high + 0.6
    y_low, y_high = _span([t.y for t in traces], layout.yaxis.range, 0.08)
    if not layout.yaxis.range and y_low > 0:
        y_low = 0.0
    right, bottom = WIDTH - RIGHT, HEIGHT - BOTTOM

    def px(x):
        return LEFT + (float(x) - x_low) / (x_high - x_low) * (right - LEFT)

    def py(y):
        return bottom - (min(max(float(y), y_low), y_high) - y_low) / (y_high - y_low) * (bottom - TOP)

    parts = []
    for shape in layout.shapes:
        if shape.type == "rect":
            a, b = sorted((px(max(shape.x0, x_low)), px(min(shape.x1, x_high))))
            parts.append(f'<rect x="{a:.1f}" y="{TOP}" width="{max(b - a, 0):.1f}" height="{bottom - TOP}" '
                         f'fill="{shape.fillcolor}" fill-opacity="{shape.opacity or 1}"/>')
    for y in ticks(y_low, y_high, 5):
        parts.append(_line(LEFT, py(y), right, py(y), GRID))
        parts.append(_write(LEFT - 8, py(y) + 4, _label(y, layout.yaxis.tickformat), "end"))
    parts.append(_line(LEFT, bottom, right, bottom, "#94A3B8"))
    for x in ticks(x_low, x_high, 8):
        if not bars or x == int(x):
            parts.append(_write(px(x), bottom + 18, _label(x, layout.xaxis.tickformat)))
    parts.append(_write((LEFT + right) / 2, HEIGHT - 10, layout.xaxis.title.text or "", size=13, color=INK))
    middle = (TOP + bottom) / 2
    parts.append(_write(16, middle, layout.yaxis.title.text or "", size=13, color=INK, extra=f' transform="rotate(-90 16 {middle:.1f})"'))
    for t in traces:
        points = [(px(x), py(y)) for x, y in zip(t.x, t.y) if math.isfinite(float(x)) and math.isfinite(float(y))]
        if t.type == "bar":
            width = max((px(1) - px(0)) * 0.8, 1)
            colors = t.marker.color
            for i, (x, y) in enumerate(points):
                color = colors if isinstance(colors, str) else colors[i] if colors is not None else LINE
                parts.append(f'<rect x="{x - width / 2:.1f}" y="{y:.1f}" width="{width:.1f}" height="{bottom - y:.1f}" fill="{color}"/>')
            continue
        mode = t.mode or "lines"
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        if t.fill:
            parts.append(f'<polygon points="{path}" fill="{t.fillcolor or "#C7D2FE"}"/>')
        elif "lines" in mode:
            dash = f' stroke-dasharray="{_dash(t.line.dash)}"' if _dash(t.line.dash) else ""
            parts.append(f'<polyline points="{path}" fill="none" stroke="{t.line.color or LINE}" stroke-width="{t.line.width or 2}" stroke-linejoin="round"{dash}/>')
        if "markers" in mode:
            for x, y in points:
                parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{(t.marker.size or 8) / 2}" fill="{t.marker.color or t.line.color or LINE}" stroke="#fff"/>')
        if "text" in mode:
            for (x, y), words in zip(points, t.text):
                side = "start" if x < LEFT + 90 else "end"
                parts.append(_write(x + (8 if side == "start" else -8), max(y - 9, TOP + 10), words, side, 13, INK, ' font-weight="600"'))
    for shape in layout.shapes:
        if shape.type == "line":
            style = (shape.line.color or MUTED, shape.line.width or 1.5, _dash(shape.line.dash))
            if shape.x0 == shape.x1:
                parts.append(_line(px(shape.x0), TOP, px(shape.x0), bottom, *style))
            else:
                parts.append(_line(LEFT, py(shape.y0), right, py(shape.y0), *style))
    for note in layout.annotations:
        parts.append(_write(right - 4, py(note.y) + 16, note.text, "end"))
    return _svg(parts, layout.title.text or "Chart")


def figure(fig):
    named = [t for t in fig.data if t.name and t.type == "scatter"] if fig.layout.showlegend is not False else []
    legend = ""
    if len(named) > 1:
        legend = '<div class="legend">' + "".join(
            f'<span><i style="border-color:{t.line.color or LINE};border-top-style:{"dashed" if _dash(t.line.dash) else "solid"}"></i>{text(t.name)}</span>'
            for t in named) + "</div>"
    return f"<figure><figcaption>{text(fig.layout.title.text or 'Chart')}</figcaption>{legend}{figure_svg(fig)}</figure>"


def interval_figure(title, estimate, low, high, reference=None, reference_label="", axis=""):
    """An estimate with its confidence interval against a reference value. An infinite limit is drawn as an arrow."""
    height, y, base = 150, 62, 104
    known = [v for v in (estimate, low, high, reference) if v is not None and math.isfinite(v)]
    pad = (max(known) - min(known) or abs(estimate) or 1) * 0.25
    x_low, x_high = min(known) - pad, max(known) + pad

    def px(x):
        return LEFT + (x - x_low) / (x_high - x_low) * (WIDTH - RIGHT - LEFT)

    parts = [_line(LEFT, base, WIDTH - RIGHT, base, "#94A3B8")]
    for x in ticks(x_low, x_high, 8):
        parts += [_line(px(x), base, px(x), base + 5, "#94A3B8"), _write(px(x), base + 20, _label(x, None))]
    parts.append(_write((LEFT + WIDTH - RIGHT) / 2, height - 6, axis, size=13, color=INK))
    if reference is not None:
        parts.append(_line(px(reference), 24, px(reference), base, "#BE123C", 1.5, "6 5"))
        parts.append(_write(px(reference), 16, reference_label, color="#BE123C", size=13))
    ends = [px(low) if math.isfinite(low) else LEFT, px(high) if math.isfinite(high) else WIDTH - RIGHT]
    parts.append(_line(ends[0], y, ends[1], y, LINE, 4))
    for value, x, way in ((low, ends[0], 1), (high, ends[1], -1)):
        if math.isfinite(value):
            parts.append(_line(x, y - 9, x, y + 9, LINE, 3))
        else:
            parts.append(f'<polygon points="{x:.1f},{y} {x + way * 13:.1f},{y - 8} {x + way * 13:.1f},{y + 8}" fill="{LINE}"/>')
    parts.append(f'<circle cx="{px(estimate):.1f}" cy="{y}" r="7" fill="{LINE}" stroke="#fff" stroke-width="2"/>')
    return f"<figure><figcaption>{text(title)}</figcaption>{_svg(parts, title, height)}</figure>"


# --- Page -------------------------------------------------------------------
def _section(title, *body):
    return f"<section><h2>{title}</h2>{''.join(body)}</section>"


def _bullets(items):
    return "<ul>" + "".join(f"<li>{text(i)}</li>" for i in items) + "</ul>"


def _table(name, data):
    data = pd.DataFrame(data)
    keep = " class='keep'" if len(data) <= 15 else ""  # Short tables stay on one printed page
    return f"<div{keep}><h3>{text(name)}</h3>{data.to_html(border=0, index=not isinstance(data.index, pd.RangeIndex))}</div>"


def _inputs(items):
    rows = "".join(f"<div{' class=wide' if len(str(label)) + len(str(value)) > 58 else ''}><dt>{text(label)}</dt><dd>{text(value)}</dd></div>"
                   for label, value in items)
    return f'<dl class="inputs">{rows}</dl>'


def _cards(items):
    return '<div class="cards">' + "".join(
        f'<div class="card"><div class="name">{text(name)}</div><div class="value">{text(value)}</div>'
        + (f'<p class="meaning">{text(meaning)}</p>' if meaning else "") + "</div>" for name, value, meaning in items) + "</div>"


def build(title, r, project="", author="", notes=""):
    """The whole report, from the record kept by ui.py."""
    details = [("Date", f"{datetime.now():%B %d, %Y, %H:%M}"), ("Project", project.strip()), ("Prepared by", author.strip())]
    parts = []
    if r.get("answer"):
        headline, detail, variant = r["answer"]
        back, ink = VARIANTS[variant]
        parts.append(f'<div class="answer" style="background:{back};border-color:{ink}"><strong style="color:{ink}">{text(headline)}</strong>'
                     f"<p>{text(detail)}</p></div>")
    if r.get("warnings"):
        parts.append(f'<div class="caution"><b>Cautions</b>{_bullets(r["warnings"])}</div>')
    if parts:
        parts = ["<section>", *parts, "</section>"]
    if notes.strip():
        parts.append(_section("Notes", f'<p class="notes">{text(notes.strip())}</p>'))
    if r.get("results"):
        parts.append(_section("Results", _cards(r["results"])))
    drawings = [interval_figure(**i) for i in r.get("intervals", [])] + [figure(f) for f in r.get("charts", [])]
    if drawings:
        parts.append(_section("Charts" if len(drawings) > 1 else "Chart", *drawings))
    if r.get("result_tables"):
        parts.append(_section("Supporting tables", *(_table(*t) for t in r["result_tables"])))
    if r.get("inputs") or r.get("tables"):
        parts.append(_section("Inputs", _inputs(r["inputs"]) if r["inputs"] else "", *(_table(*t) for t in r["tables"])))
    if r.get("method"):
        parts.append(_section("Method", *(f"<p>{text(m)}</p>" for m in r["method"])))
    if r.get("assumptions"):
        parts.append(_section("Assumptions", _bullets(r["assumptions"])))
    heading = "".join(f"<div><dt>{name}</dt><dd>{text(value)}</dd></div>" for name, value in details if value)
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>{text(title)}</title><style>{STYLE}</style></head><body>"
            f"<main><header><button class='print' onclick='window.print()'>Print or save as PDF</button><p class='kind'>Statistical analysis report</p><h1>{text(title)}</h1><dl class='details'>{heading}</dl></header>"
            f"<div class='content'>{''.join(parts)}<footer>Generated by Sampling Statistics Explorer.</footer></div></main></body></html>")
