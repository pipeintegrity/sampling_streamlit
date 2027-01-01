"""The downloadable report: one self-contained HTML page that works offline and prints cleanly.

Charts are drawn as SVG, so the file needs no JavaScript library and the charts stay sharp in print.
"""
import html
import re
from datetime import datetime

import charts

VARIANTS = {
    "default": ("#EEF2FF", "#3730A3"),
    "warning": ("#FFFBEB", "#92400E"),
    "danger": ("#FFF1F2", "#BE123C"),
    "success": ("#ECFDF5", "#047857"),
}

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
.info{background:#FFFBEB;border-left:4px solid #F59E0B;border-radius:0 8px 8px 0;padding:14px 20px 8px;margin-top:20px;break-inside:avoid}
.info h2{border:0;padding:0;margin-bottom:6px;font-size:14.5px}.info ul{margin-bottom:8px}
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


def empty():
    """A blank record of one page. Each app fills it as the page is drawn."""
    return {"inputs": [], "tables": [], "answer": None, "results": [], "result_tables": [], "charts": [],
            "intervals": [], "cards": [], "warnings": [], "method": [], "assumptions": []}


def text(value):
    """Escape a value and drop any tags or bold marks used on screen."""
    if isinstance(value, float):
        value = f"{value:.10g}"
    return html.escape(html.unescape(re.sub(r"<[^>]+>", "", str(value)))).replace("**", "")


# --- Charts -----------------------------------------------------------------
def svg(drawing):
    parts = []
    for kind, *shape in drawing.shapes:
        if kind == "line":
            points, color, width, dashed = shape
            path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
            dash = ' stroke-dasharray="6 5"' if dashed else ""
            parts.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"{dash}/>')
        elif kind == "polygon":
            points, color = shape
            parts.append(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="{color}"/>')
        elif kind == "rect":
            x0, y0, x1, y1, color = shape
            parts.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="{color}"/>')
        elif kind == "circle":
            x, y, radius, color = shape
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}" stroke="#fff"/>')
        else:
            x, y, words, anchor, size, color, bold, angle = shape
            extra = (' font-weight="600"' if bold else "") + (f' transform="rotate(-{angle} {x:.1f} {y:.1f})"' if angle else "")
            parts.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" fill="{color}"{extra}>{text(words)}</text>')
    return (f'<svg viewBox="0 0 {drawing.width} {drawing.height}" role="img" aria-label="{text(drawing.title)}" '
            f'font-family="Segoe UI,Helvetica,Arial,sans-serif">{"".join(parts)}</svg>')


def figure(item):
    named = [s for s in item.series if s.name] if getattr(item, "legend", False) else []
    legend = '<div class="legend">' + "".join(
        f'<span><i style="border-color:{s.color};border-top-style:{"dashed" if s.dashed else "solid"}"></i>{text(s.name)}</span>'
        for s in named) + "</div>" if named else ""
    return f"<figure><figcaption>{text(item.title)}</figcaption>{legend}{svg(charts.draw(item))}</figure>"


# --- Page -------------------------------------------------------------------
def _section(title, *body):
    return f"<section><h2>{title}</h2>{''.join(body)}</section>"


def _bullets(items):
    return "<ul>" + "".join(f"<li>{text(i)}</li>" for i in items) + "</ul>"


def _table(name, columns, rows):
    keep = " class='keep'" if len(rows) <= 15 else ""  # Short tables stay on one printed page
    head = "".join(f"<th>{text(c)}</th>" for c in columns)
    body = "".join("<tr>" + "".join(f"<td>{text(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f"<div{keep}><h3>{text(name)}</h3><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def _inputs(items):
    rows = "".join(f"<div{' class=wide' if len(str(label)) + len(str(value)) > 58 else ''}><dt>{text(label)}</dt><dd>{text(value)}</dd></div>"
                   for label, value in items)
    return f'<dl class="inputs">{rows}</dl>'


def _cards(items):
    return '<div class="cards">' + "".join(
        f'<div class="card"><div class="name">{text(name)}</div><div class="value">{text(value)}</div>'
        + (f'<p class="meaning">{text(meaning)}</p>' if meaning else "") + "</div>" for name, value, meaning in items) + "</div>"


def build(title, r, project="", author="", notes=""):
    """The whole report, from the record kept while the page was drawn."""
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
    drawings = [figure(item) for item in r.get("intervals", []) + r.get("charts", [])]
    if drawings:
        parts.append(_section("Charts" if len(drawings) > 1 else "Chart", *drawings))
    if r.get("result_tables"):
        parts.append(_section("Supporting tables", *(_table(*t) for t in r["result_tables"])))
    for name, words in r.get("cards", []):  # the app's own HTML, never text someone entered
        parts.append(f'<section class="info"><h2>{text(name)}</h2>{words}</section>')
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
