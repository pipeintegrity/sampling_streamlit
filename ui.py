"""Shared Streamlit components. Inputs and results are recorded as they are drawn, for the report."""
import html

import streamlit as st

import report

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
                               "result_tables": [], "charts": [], "intervals": [], "warnings": [], "method": [], "assumptions": []}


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
        f'<h3 style="font-size: 13px; font-weight: bold; '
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
    """The main conclusion at the top of a page."""
    s = STYLES[variant]
    st.html(
        f'<div role="status" style="background-color: {s["bg"]}; border: 1px solid {s["border"]}; '
        f'border-left: 6px solid {s["text"]}; padding: 20px 24px; border-radius: 12px; margin-bottom: 12px;">'
        f'<div style="font-size: 22px; font-weight: 800; color: {s["text"]}; line-height: 1.3;">{html.escape(headline)}</div>'
        f'<div style="margin-top: 8px; color: #334155; font-size: 15px; line-height: 1.55;">{html.escape(detail)}</div></div>'
    )
    st.session_state.report["answer"] = (headline, detail, variant)


def chart(fig):
    st.plotly_chart(fig, width="stretch")
    _record("charts", fig)


def result_table(title, data):
    """Copy a table of results to the report. The page draws its own."""
    _record("result_tables", (title, data))


def report_interval(title, estimate, low, high, reference=None, reference_label="", axis=""):
    """Add a drawing of a confidence interval to the report."""
    _record("intervals", dict(title=title, estimate=estimate, low=low, high=high, reference=reference,
                              reference_label=reference_label, axis=axis))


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
def build_report(title, **details):
    return report.build(title, st.session_state.report, **details)
