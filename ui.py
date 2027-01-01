"""The Streamlit version of the interface in toolkit.py. Inputs and results are recorded for the report as they are drawn."""
import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from charts import BAND, MARK, Interval

import report

INK_SOFT = "#334155"
STYLES = {
    "default": {"bg": "#EEF2FF", "border": "#C7D2FE", "text": "#3730A3"},
    "warning": {"bg": "#FFFBEB", "border": "#FDE68A", "text": "#92400E"},
    "danger": {"bg": "#FFF1F2", "border": "#FECDD3", "text": "#BE123C"},
    "success": {"bg": "#ECFDF5", "border": "#A7F3D0", "text": "#047857"},
}


# --- Report recording -------------------------------------------------------
def start_report():
    """Clear the record. Streamlit reruns the whole script, so this is called once per run."""
    st.session_state.report = report.empty()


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


def table_input(title, columns, rows, key, row_names=None):
    """An editable table. Returns the complete rows."""
    data = pd.DataFrame(rows, columns=columns, index=row_names)
    edited = st.data_editor(data, num_rows="dynamic", width="stretch", key=key).dropna()
    rows = edited.values.tolist()
    if row_names is None:
        _record("tables", (title, columns, rows))
    else:
        _record("tables", (title, ["", *columns], [[name, *row] for name, row in zip(edited.index, rows)]))
    return rows


# --- Layout -----------------------------------------------------------------
def page(title, caption, guide=None, split=True):
    """Start a page. Returns the places for the inputs and the results."""
    st.title(title)
    st.caption(caption)
    if guide is None:
        st.markdown("---")
        return st.columns(2) if split else None
    with st.expander("Purpose and variables"):
        st.markdown(guide)
    return st.columns([2, 3], gap="large")


columns, subheader, caption, error, info = st.columns, st.subheader, st.caption, st.error, st.info


def heading(words):
    st.markdown(f"**{words}**")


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
    """An important card, which the report also shows."""
    _card(title, content_html)
    _record("cards", (title, content_html))


def _card(title, content_html):
    st.html(
        f'<div style="background-color: #FFFBEB; border-left: 4px solid #F59E0B; padding: 20px; '
        f'border-radius: 0 12px 12px 0; margin-top: 20px; margin-bottom: 20px;">'
        f'<div style="display: flex; align-items: center; gap: 8px; color: #78350F; font-weight: bold; margin-bottom: 12px;">'
        f'<span>ℹ️</span> <strong>{title}</strong>'
        f'</div>'
        f'<div style="color: #334155; font-size: 13.5px; line-height: 1.6;">{content_html}</div>'
        f'</div>'
    )


def about(title, content_html):
    """Background reading for a tool."""
    _card(title, content_html)


def answer(headline, detail, variant="success"):
    """The main conclusion at the top of a page."""
    s = STYLES[variant]
    st.html(
        f'<div role="status" style="background-color: {s["bg"]}; border: 1px solid {s["border"]}; '
        f'border-left: 6px solid {s["text"]}; padding: 20px 24px; border-radius: 12px; margin-bottom: 12px;">'
        f'<div style="font-size: 22px; font-weight: 800; color: {s["text"]}; line-height: 1.3;">{html.escape(headline)}</div>'
        f'<div style="margin-top: 8px; color: #334155; font-size: 15px; line-height: 1.55;">{html.escape(detail)}</div></div>'
    )
    st.session_state.report["answer"] = (headline, detail, variant)


def _plotly(chart):
    fig = go.Figure()
    for low, high in chart.bands:
        fig.add_vrect(x0=low, x1=high, fillcolor=BAND, opacity=1, layer="below", line_width=0)
    y_format = ".1%" if chart.percent else ".4g"
    for s in chart.series:
        style = dict(x=s.x, y=s.y, name=s.name, showlegend=chart.legend and bool(s.name),
                     hovertemplate=f"{chart.x_label}: %{{x}}<br>{chart.y_label}: %{{y:{y_format}}}<extra></extra>")
        if s.kind == "bar":
            fig.add_bar(marker_color=s.color, **style)
        elif s.kind == "area":
            fig.add_scatter(fill="toself", fillcolor=s.color, mode="none", **{**style, "hovertemplate": None, "hoverinfo": "skip"})
        else:
            mode = "+".join(["lines"] * (s.kind == "line") + ["markers"] * (s.markers or s.kind == "points") + ["text"] * bool(s.labels))
            fig.add_scatter(mode=mode, line=dict(color=s.color, width=s.width, dash="dash" if s.dashed else None),
                            marker=dict(color=s.color, size=s.size, line=dict(color="white", width=2 if s.labels else 0)),
                            text=s.labels or None, textposition="top left", textfont=dict(color=INK_SOFT, size=13), **style)
    if chart.vline is not None:
        fig.add_vline(x=chart.vline, line_dash="dash", line_color=MARK, line_width=2)
    if chart.target is not None:
        fig.add_hline(y=chart.target, line_dash="dash", line_color="#64748B", line_width=1.5, annotation_text=f"Target {chart.target:.0%}",
                      annotation_position="bottom right", annotation_font_color=INK_SOFT)
    fig.update_xaxes(title=chart.x_label)
    fig.update_yaxes(title=chart.y_label)
    if chart.height:
        return fig.update_layout(title=chart.title, height=chart.height, margin=dict(l=20, r=20, t=40, b=20))
    fig.update_layout(title=dict(text=chart.title, font=dict(size=15)), height=330, margin=dict(l=10, r=10, t=45, b=10),
                      plot_bgcolor="white", paper_bgcolor="white", font=dict(color=INK_SOFT))
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#E2E8F0", zeroline=False)
    if chart.percent:
        fig.update_yaxes(tickformat=".0%", range=[0, 1.12])
    return fig


def chart(item):
    st.plotly_chart(_plotly(item), width="stretch")
    _record("charts", item)


def result_table(title, columns, rows, plain=False):
    data = pd.DataFrame(rows, columns=columns)
    if plain:
        st.table(data)
    else:
        st.subheader(title)
        st.dataframe(data, hide_index=True, width="stretch")
    _record("result_tables", (title, columns, rows))


def report_interval(title, estimate, low, high, reference=None, reference_label="", axis=""):
    """Add a drawing of a confidence interval to the report."""
    _record("intervals", Interval(title, estimate, low, high, reference, reference_label, axis))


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
