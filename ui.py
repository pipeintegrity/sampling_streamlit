"""Shared Streamlit components. Inputs and results are recorded as they are drawn, for the report."""
import html
import re
from datetime import datetime

import pandas as pd
import streamlit as st

STYLES = {
    "default": {"bg": "#EEF2FF", "border": "#C7D2FE", "text": "#3730A3"},
    "warning": {"bg": "#FFFBEB", "border": "#FDE68A", "text": "#92400E"},
    "danger": {"bg": "#FFF1F2", "border": "#FECDD3", "text": "#BE123C"},
    "success": {"bg": "#ECFDF5", "border": "#A7F3D0", "text": "#047857"},
}


# --- Report recording -------------------------------------------------------
def start_report():
    """Clear the record. Streamlit reruns the whole script, so this is called once per run."""
    st.session_state.report = {"inputs": [], "tables": [], "answer": None, "results": [],
                               "warnings": [], "method": [], "assumptions": []}


def _record(section, item):
    st.session_state.report[section].append(item)


def number_input(label, *args, report_label=None, **kwargs):
    value = st.number_input(label, *args, **kwargs)
    _record("inputs", (report_label or label, value))
    return value


def radio(label, *args, **kwargs):
    value = st.radio(label, *args, **kwargs)
    _record("inputs", (label, value))
    return value


def selectbox(label, *args, **kwargs):
    value = st.selectbox(label, *args, **kwargs)
    _record("inputs", (label, value))
    return value


def checkbox(label, *args, **kwargs):
    value = st.checkbox(label, *args, **kwargs)
    _record("inputs", (label, "Yes" if value else "No"))
    return value


def text_area(label, *args, **kwargs):
    value = st.text_area(label, *args, **kwargs)
    _record("inputs", (label, " ".join(value.split())))
    return value


def data_editor(title, data, **kwargs):
    edited = st.data_editor(data, num_rows="dynamic", width="stretch", **kwargs)
    _record("tables", (title, edited))
    return edited


# --- Output components ------------------------------------------------------
def result_card(title, value, unit="", description="", variant="default"):
    s = STYLES.get(variant, STYLES["default"])
    desc_html = (f'<p style="margin-top: 12px; color: #475569; font-size: 13px; line-height: 1.5;">{description}</p>'
                 if description else '')
    st.html(
        f'<div style="background-color: {s["bg"]}; border: 1px solid {s["border"]}; color: {s["text"]}; '
        f'padding: 20px; border-radius: 12px; margin-bottom: 15px;">'
        f'<h3 style="font-size: 11px; font-weight: bold; text-transform: uppercase; letter-spacing: 0.05em; '
        f'margin-bottom: 8px; opacity: 0.8; color: {s["text"]};">{title}</h3>'
        f'<div style="display: flex; align-items: baseline; gap: 6px;">'
        f'<span style="font-size: 28px; font-weight: 900;">{value}</span>'
        f'<span style="font-size: 14px; font-weight: 500; opacity: 0.8;">{unit}</span>'
        f'</div>{desc_html}</div>'
    )
    _record("results", (title, f"{value} {unit}".strip(), description))


def insight_box(title, content_html):
    st.html(
        f'<div style="background-color: #FFFBEB; border-left: 4px solid #F59E0B; padding: 20px; '
        f'border-radius: 0 12px 12px 0; margin-top: 20px; margin-bottom: 20px;">'
        f'<div style="display: flex; align-items: center; gap: 8px; color: #78350F; font-weight: bold; margin-bottom: 12px;">'
        f'<span>ℹ️</span> <strong>{title}</strong>'
        f'</div>'
        f'<div style="color: #334155; font-size: 13.5px; line-height: 1.6;">{content_html}</div>'
        f'</div>'
    )


def answer(headline, detail, variant="default"):
    """The plain-English answer at the top of a guided page."""
    s = STYLES[variant]
    st.html(
        f'<div role="status" style="background-color: {s["bg"]}; border: 1px solid {s["border"]}; '
        f'border-left: 6px solid {s["text"]}; padding: 20px 24px; border-radius: 12px; margin-bottom: 12px;">'
        f'<div style="font-size: 22px; font-weight: 800; color: {s["text"]}; line-height: 1.3;">{html.escape(headline)}</div>'
        f'<div style="margin-top: 8px; color: #334155; font-size: 15px; line-height: 1.55;">{html.escape(detail)}</div></div>'
    )
    st.session_state.report["answer"] = (headline, detail)


def caution(text):
    st.warning(text, icon="⚠️")
    _record("warnings", text)


def notes(method, assumptions):
    """Method and assumptions, shown on the page and copied to the report."""
    with st.expander("Method and assumptions"):
        st.markdown(method)
        st.markdown("\n".join(f"- {a}" for a in assumptions))
    _record("method", method)
    st.session_state.report["assumptions"].extend(assumptions)


# --- Report -----------------------------------------------------------------
def _text(value):
    """Escape a value for the report and drop any tags or bold marks used on screen."""
    if isinstance(value, float):
        value = f"{value:.10g}"
    return html.escape(html.unescape(re.sub(r"<[^>]+>", "", str(value)))).replace("**", "")


def _table(rows, header):
    head = "".join(f"<th>{h}</th>" for h in header)
    body = "".join("<tr>" + "".join(f"<td>{_text(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def build_report(title):
    r = st.session_state.report
    parts = [f"<h1>{_text(title)}</h1>",
             f"<p class='meta'>Sampling Statistics Explorer, {datetime.now():%Y-%m-%d %H:%M}</p>"]
    if r["answer"]:
        parts.append(f"<div class='answer'><strong>{_text(r['answer'][0])}</strong><p>{_text(r['answer'][1])}</p></div>")
    if r["warnings"]:
        parts.append("<h2>Cautions</h2><ul>" + "".join(f"<li>{_text(w)}</li>" for w in r["warnings"]) + "</ul>")
    parts.append("<h2>Inputs</h2>")
    if r["inputs"]:
        parts.append(_table(r["inputs"], ["Input", "Value"]))
    for name, data in r["tables"]:
        parts.append(f"<h3>{_text(name)}</h3>" + pd.DataFrame(data).to_html(border=0, index=not isinstance(data.index, pd.RangeIndex)))
    if r["results"]:
        parts.append("<h2>Results</h2>" + _table(r["results"], ["Result", "Value", "Meaning"]))
    if r["method"]:
        parts.append("<h2>Method</h2>" + "".join(f"<p>{_text(m)}</p>" for m in r["method"]))
    if r["assumptions"]:
        parts.append("<h2>Assumptions</h2><ul>" + "".join(f"<li>{_text(a)}</li>" for a in r["assumptions"]) + "</ul>")
    style = ("body{font:15px/1.5 Arial,sans-serif;color:#0f172a;max-width:780px;margin:32px auto;padding:0 20px}"
             "h1{font-size:24px;margin-bottom:4px}h2{font-size:17px;margin-top:28px}.meta{color:#475569;margin-top:0}"
             ".answer{border-left:5px solid #4338ca;background:#eef2ff;padding:12px 18px}.answer p{margin:6px 0 0}"
             "table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:6px 10px;"
             "border-bottom:1px solid #cbd5e1;overflow-wrap:anywhere}@media print{body{margin:0;max-width:none}}")
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{_text(title)}</title>"
            f"<style>{style}</style></head><body>{''.join(parts)}</body></html>")
