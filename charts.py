"""Chart descriptions, and the drawing shared by the report (SVG) and the desktop app (canvas)."""
import math
from dataclasses import dataclass, field

import numpy as np

INK, MUTED, GRID, LINE, RED = "#0F172A", "#475569", "#E2E8F0", "#4F46E5", "#BE123C"
BAND, MARK = "#E8ECF2", "#312E81"  # shaded regions, and the line at an observed value
LEFT, RIGHT, TOP, BOTTOM = 68, 20, 16, 52


@dataclass
class Series:
    x: object
    y: object
    kind: str = "line"  # line, points, bar or area
    color: object = LINE  # one color, or one per bar
    width: float = 2
    dashed: bool = False
    markers: bool = False
    size: float = 8
    name: str = ""
    labels: tuple = ()


@dataclass
class Chart:
    title: str
    x_label: str
    y_label: str
    series: list
    bands: list = field(default_factory=list)  # shaded (x0, x1) ranges
    vline: float = None
    target: float = None  # labelled horizontal line
    percent: bool = False
    height: int = None  # set for the compact Streamlit style
    legend: bool = False


@dataclass
class Interval:
    """An estimate with its confidence interval against a reference value."""
    title: str
    estimate: float
    low: float
    high: float
    reference: float = None
    reference_label: str = ""
    axis: str = ""


@dataclass
class Drawing:
    """Shapes in drawing units. Each shape is a tuple that starts with its type."""
    title: str
    width: float
    height: float
    shapes: list
    points: list = field(default_factory=list)  # (x, y, description) for hovering


def ticks(low, high, count=6):
    """Round tick values inside a range."""
    raw = (high - low) / count
    size = 10 ** math.floor(math.log10(raw))
    step = next(m * size for m in (1, 2, 2.5, 5, 10) if m * size >= raw * 0.999)
    first = math.ceil(low / step - 1e-9)
    return [round(i * step, 12) for i in range(first, math.floor(high / step + 1e-9) + 1)]


def tick_label(value, percent=False):
    return f"{value * 100:g}%" if percent else f"{value:,.10g}"


def _line(x1, y1, x2, y2, color, width=1.0, dashed=False):
    return ("line", [(x1, y1), (x2, y2)], color, width, dashed)


def _text(x, y, words, anchor="middle", size=12.5, color=MUTED, bold=False, angle=0):
    return ("text", x, y, words, anchor, size, color, bold, angle)


def _span(values, pad):
    values = np.concatenate([np.asarray(v, float) for v in values])
    values = values[np.isfinite(values)]
    low, high = float(values.min()), float(values.max())
    if low == high:
        low, high = low - 0.5, high + 0.5
    return low, high + pad * (high - low)


def draw(item, width=720, height=None):
    return (_draw_interval if isinstance(item, Interval) else _draw_chart)(item, width, height)


def _draw_chart(chart, width, height):
    height = height or 300
    bars = any(s.kind == "bar" for s in chart.series)
    x_low, x_high = _span([s.x for s in chart.series], 0)
    if bars:
        x_low, x_high = x_low - 0.6, x_high + 0.6
    y_low, y_high = (0.0, 1.12) if chart.percent else _span([s.y for s in chart.series], 0.08)
    y_low = min(y_low, 0.0)
    right, bottom = width - RIGHT, height - BOTTOM

    def px(x):
        return LEFT + (float(x) - x_low) / (x_high - x_low) * (right - LEFT)

    def py(y):
        return bottom - (min(max(float(y), y_low), y_high) - y_low) / (y_high - y_low) * (bottom - TOP)

    shapes, hover = [], []
    for low, high in chart.bands:
        a, b = px(max(low, x_low)), px(min(high, x_high))
        if b > a:
            shapes.append(("rect", a, TOP, b, bottom, BAND))
    for y in ticks(y_low, y_high, max(3, min(6, round((bottom - TOP) / 45)))):
        shapes += [_line(LEFT, py(y), right, py(y), GRID), _text(LEFT - 8, py(y) + 4, tick_label(y, chart.percent), "end")]
    shapes.append(_line(LEFT, bottom, right, bottom, "#94A3B8"))
    for x in ticks(x_low, x_high, max(3, min(10, round((right - LEFT) / 80)))):
        if not bars or x == int(x):
            shapes.append(_text(px(x), bottom + 18, tick_label(x)))
    shapes.append(_text((LEFT + right) / 2, height - 10, chart.x_label, size=13, color=INK))
    shapes.append(_text(16, (TOP + bottom) / 2, chart.y_label, size=13, color=INK, angle=90))
    if chart.target is not None:
        shapes += [_line(LEFT, py(chart.target), right, py(chart.target), "#64748B", 1.5, True),
                   _text(right - 4, py(chart.target) + 16, f"Target {chart.target:.0%}", "end")]
    for s in chart.series:
        pairs = [(float(x), float(y)) for x, y in zip(s.x, s.y) if math.isfinite(float(x)) and math.isfinite(float(y))]
        points = [(px(x), py(y)) for x, y in pairs]
        if s.kind == "area":
            shapes.append(("polygon", points, s.color))
            continue
        hover += [(a, b, f"{s.name + ': ' if s.name else ''}{chart.x_label} = {x:,.5g}, {chart.y_label} = {f'{y:.1%}' if chart.percent else f'{y:,.4g}'}")
                  for (a, b), (x, y) in zip(points, pairs)]
        if s.kind == "bar":
            half = max((px(1) - px(0)) * 0.4, 0.5)
            for i, (x, y) in enumerate(points):
                shapes.append(("rect", x - half, y, x + half, bottom, s.color if isinstance(s.color, str) else s.color[i]))
            continue
        if s.kind == "line":
            shapes.append(("line", points, s.color, s.width, s.dashed))
        if s.kind == "points" or s.markers:
            shapes += [("circle", x, y, s.size / 2, s.color) for x, y in points]
        for (x, y), words in zip(points, s.labels):
            side = "start" if x < LEFT + 90 else "end"
            shapes.append(_text(x + (8 if side == "start" else -8), max(y - 9, TOP + 10), words, side, 13, INK, True))
    if chart.vline is not None and x_low <= chart.vline <= x_high:
        shapes.append(_line(px(chart.vline), TOP, px(chart.vline), bottom, MARK, 2, True))
    return Drawing(chart.title, width, height, shapes, hover)


def _draw_interval(item, width, height):
    height, y, base = 150, 62, 104
    known = [v for v in (item.estimate, item.low, item.high, item.reference) if v is not None and math.isfinite(v)]
    pad = (max(known) - min(known) or abs(item.estimate) or 1) * 0.25
    x_low, x_high = min(known) - pad, max(known) + pad

    def px(x):
        return LEFT + (x - x_low) / (x_high - x_low) * (width - RIGHT - LEFT)

    shapes = [_line(LEFT, base, width - RIGHT, base, "#94A3B8")]
    for x in ticks(x_low, x_high, max(3, min(8, round((width - LEFT - RIGHT) / 80)))):
        shapes += [_line(px(x), base, px(x), base + 5, "#94A3B8"), _text(px(x), base + 20, tick_label(x))]
    shapes.append(_text((LEFT + width - RIGHT) / 2, height - 6, item.axis, size=13, color=INK))
    if item.reference is not None:
        shapes += [_line(px(item.reference), 24, px(item.reference), base, RED, 1.5, True),
                   _text(px(item.reference), 16, item.reference_label, color=RED, size=13)]
    # An infinite limit is drawn as an arrow to the edge
    ends = [px(item.low) if math.isfinite(item.low) else LEFT, px(item.high) if math.isfinite(item.high) else width - RIGHT]
    shapes.append(_line(ends[0], y, ends[1], y, LINE, 4))
    hover = [(px(item.estimate), y, f"Estimate = {item.estimate:,.5g}")]
    for value, x, way, name in ((item.low, ends[0], 1, "Lower"), (item.high, ends[1], -1, "Upper")):
        if math.isfinite(value):
            shapes.append(_line(x, y - 9, x, y + 9, LINE, 3))
            hover.append((x, y, f"{name} limit = {value:,.5g}"))
        else:
            shapes.append(("polygon", [(x, y), (x + way * 13, y - 8), (x + way * 13, y + 8)], LINE))
    shapes.append(("circle", px(item.estimate), y, 7, LINE))
    return Drawing(item.title, width, height, shapes, hover)
