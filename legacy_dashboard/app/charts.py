"""Charts drawn on the server as plain SVG and HTML.

Old browsers can't run Home Assistant's chart library, but iOS 9 and
Android 4.4 show inline SVG fine. The SVGs stretch to the card's width
(preserveAspectRatio="none"), so labels stay in HTML where text can't be
squashed, and lines keep their width with vector-effect.
"""
import html
import math


def E(value):
    """Escaped text. Settings can also hold a number (a title of 2026) or nothing."""
    return "" if value is None else html.escape(str(value))


# Home Assistant's history colours, roughly.
PALETTE = ["#44739e", "#e6a23c", "#26a69a", "#ab47bc", "#ef5350", "#7e57c2", "#9ccc65", "#29b6f6",
           "#ff7043", "#8d6e63"]
W = 1000  # SVG user units across


def color(i):
    return PALETTE[i % len(PALETTE)]


def fmt_num(v):
    if v is None:
        return "–"
    a = abs(v)
    if a >= 100:
        return "%d" % round(v)
    if a >= 10:
        return ("%.1f" % v).rstrip("0").rstrip(".")
    return ("%.2f" % v).rstrip("0").rstrip(".")


def _scale(lo, hi):
    if lo == hi:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.08
    return lo - pad, hi + pad


def nice_ticks(lo, hi, most=6):
    """Round values that cover lo..hi: [13, 13.5, ...], and how many decimals they need."""
    if hi <= lo:
        lo, hi = (0.0, 1.0) if lo == 0 else (lo - 1.0, hi + 1.0)
    raw = (hi - lo) / (most - 1)
    mag = 10 ** math.floor(math.log10(raw))
    for step in [m * mag for m in (1, 2, 2.5, 5, 10, 20, 25)]:
        first, last = math.floor(lo / step + 1e-9), math.ceil(hi / step - 1e-9)
        if last - first < most:
            break
    dec = next((d for d in range(0, 7) if abs(round(step, d) - step) < step * 1e-6), 7)
    return [k * step for k in range(int(first), int(last) + 1)], dec


def axis_chart(shapes, ys, dec, xs, unit, height, fmt=str):
    """A chart with a scale: grid lines, values on the left and times below.

    shapes: SVG in W x height units. ys: the tick values, which span the height.
    xs: [(fraction of the width, label), ...].
    """
    lo, hi = ys[0], ys[-1]
    names = [fmt("%.*f" % (dec, v + 0.0)) for v in ys]
    names = ["0" if n.strip("-0.") == "" else n for n in names]
    grid, left, below = [], [], []
    for v, name in zip(ys, names):
        p = (hi - v) / (hi - lo)
        grid.append('<line x1="0" x2="%d" y1="%.1f" y2="%.1f"/>' % (W, p * height, p * height))
        left.append('<span class="ayl" style="top:%.2f%%">%s</span>' % (p * 100, E(name)))
    for p, name in xs:
        if name is None:
            continue
        grid.append('<line x1="%.1f" x2="%.1f" y1="0" y2="%d"/>' % (p * W, p * W, height))
        if 0.02 <= p <= 0.95:
            below.append('<span style="left:%.2f%%">%s</span>' % (p * 100, E(name)))
    svg = ('<svg class="csvg" viewBox="0 0 %d %d" preserveAspectRatio="none" style="height:%dpx">'
           '<g class="agrid">%s</g>%s</svg>') % (
        W, height, height, "".join(grid).replace("/>", ' vector-effect="non-scaling-stroke"/>'), shapes)
    return ('<div class="chart axc" style="padding-left:%.1fem">%s<div class="aplot" style="height:%dpx">%s%s</div>'
            '<div class="axl">%s</div></div>') % (
        0.6 * max(len(n) for n in names) + 0.7, '<div class="ayu">%s</div>' % E(unit) if unit else "", height, svg,
        "".join(left), "".join(below))


def _xy(pts, t0, t1, lo, hi, height):
    span = max(1.0, t1 - t0)
    return ["%.1f,%.1f" % ((max(t0, t) - t0) / span * W, height - (v - lo) / (hi - lo) * height) for t, v in pts]


def _polyline(xy, col, width=2, opacity=1):
    return ('<polyline points="%s" fill="none" stroke="%s" stroke-width="%g"%s stroke-linejoin="round" '
            'vector-effect="non-scaling-stroke"/>') % (" ".join(xy), col, width, "" if opacity == 1 else ' stroke-opacity="%g"' % opacity)


def line_chart(series, t0, t1, unit="", height=120, fill=False, labels=True, bands=(), xs=(), fmt=str):
    """series: [(colour, [(t, value), ...]), ...] with t in epoch seconds.

    bands: [(colour, lowest points, highest points), ...], shaded areas behind the lines.
    labels: draw the scale, with the times xs = [(t, label), ...] below.
    """
    vals = [v for _, pts in series for _, v in pts] + [v for _, a, b in bands for _, v in a + b]
    if not vals:
        return '<div class="chart empty">No data</div>'
    if labels:
        ys, dec = nice_ticks(min(vals), max(vals))
        lo, hi = ys[0], ys[-1]
    else:
        lo, hi = _scale(min(vals), max(vals))
    paths = []
    for col, low, high in bands:
        a, b = _xy(low, t0, t1, lo, hi, height), _xy(high, t0, t1, lo, hi, height)
        paths.append('<polygon points="%s %s" fill="%s" fill-opacity=".22" stroke="none"/>' % (" ".join(a), " ".join(b[::-1]), col))
        paths.append(_polyline(a, col, 1.5, .5) + _polyline(b, col, 1.5, .5))
    for col, pts in series:
        if not pts:
            continue
        xy = _xy(pts, t0, t1, lo, hi, height)
        if fill:
            paths.append('<polygon points="%s,%d %s %s,%d" fill="%s" fill-opacity=".18" stroke="none"/>' % (
                xy[0].split(",")[0], height, " ".join(xy), xy[-1].split(",")[0], height, col))
        paths.append(_polyline(xy, col))
    if labels:
        span = max(1.0, t1 - t0)
        return axis_chart("".join(paths), ys, dec, [((t - t0) / span, name) for t, name in xs], unit, height, fmt)
    return '<div class="chart"><svg class="csvg" viewBox="0 0 %d %d" preserveAspectRatio="none" style="height:%dpx">%s</svg></div>' % (
        W, height, height, "".join(paths))


def bar_chart(series, unit="", height=120, names=(), fmt=str):
    """series: [(colour, opacity, [value or None, ...]), ...]; every series has one value per period.
    names: a label or None for each period."""
    n = max((len(v) for _, _, v in series), default=0)
    vals = [x for _, _, v in series for x in v if x is not None]
    if not n or not vals:
        return '<div class="chart empty">No data</div>'
    ys, dec = nice_ticks(min(0.0, min(vals)), max(0.0, max(vals)))
    lo, hi = ys[0], ys[-1]
    slot = float(W) / n
    bw = slot * 0.8 / len(series)
    rects = []
    zero = height - (0 - lo) / (hi - lo) * height
    for si, (col, opacity, v) in enumerate(series):
        for i, x in enumerate(v):
            if x is None:
                continue
            y = height - (x - lo) / (hi - lo) * height
            top, bot = min(y, zero), max(y, zero)
            rects.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"%s/>' % (
                i * slot + slot * 0.1 + si * bw, top, bw, max(0.5, bot - top), col,
                "" if opacity == 1 else ' fill-opacity="%g"' % opacity))
    return axis_chart("".join(rects), ys, dec, [((i + 0.5) / n, name) for i, name in enumerate(names)], unit, height, fmt)


def stacked_chart(series, unit="", height=140):
    """series: [(colour, [value or None, ...]), ...] stacked per period; negative values go down."""
    n = max((len(v) for _, v in series), default=0)
    if not n or not any(x for _, v in series for x in v):
        return '<div class="chart empty">No data for this period yet</div>'
    ups, downs = [0.0] * n, [0.0] * n
    boxes = []  # period, from, to, colour
    for col, v in series:
        for i, x in enumerate(v):
            if not x:
                continue
            side = ups if x > 0 else downs
            boxes.append((i, side[i], side[i] + x, col))
            side[i] += x
    hi, lo = max(ups), min(downs)
    slot = float(W) / n
    y = lambda v: height - (v - lo) / (hi - lo) * height  # noqa: E731
    rects = ['<rect x="%.1f" y="%.2f" width="%.1f" height="%.2f" fill="%s"/>' % (
        i * slot + slot * 0.1, min(y(a), y(b)), slot * 0.8, abs(y(a) - y(b)), col) for i, a, b, col in boxes]
    if lo < 0:
        rects.append('<line x1="0" x2="%d" y1="%.2f" y2="%.2f" stroke="#6f7883" stroke-width="1" '
                     'vector-effect="non-scaling-stroke"/>' % (W, y(0), y(0)))
    svg = '<svg class="csvg" viewBox="0 0 %d %d" preserveAspectRatio="none" style="height:%dpx">%s</svg>' % (
        W, height, height, "".join(rects))
    u = (" " + E(unit)) if unit else ""
    return '<div class="chart"><div class="cax"><span>%s%s</span><span>%s</span></div>%s</div>' % (
        fmt_num(hi), u, fmt_num(lo) + u if lo < 0 else "0", svg)


def timeline(rows, t0, t1):
    """rows: [(name_html, [(start, end, colour, label), ...]), ...] -> HTML bars."""
    span = max(1.0, t1 - t0)
    out = []
    for name, segs in rows:
        bars = []
        for s, e, col, label in segs:
            s, e = max(t0, s), min(t1, e)
            if e <= s:
                continue
            w = (e - s) / span * 100
            bars.append('<span style="width:%.3f%%;background:%s%s" title="%s">%s</span>' % (
                w, col, ";color:#e8eaed" if col in ("#3a434e", "#20262d") else "", E(label), E(label) if w > 12 else ""))
        out.append('<div class="tlrow"><div class="tlname">%s</div><div class="tlbar">%s</div></div>' % (name, "".join(bars)))
    return '<div class="timeline">%s</div>' % "".join(out)


def _arc(p0, p1, r=40, cx=50, cy=50):
    """Arc along the gauge's half circle between fractions p0..p1 (0 = left, 1 = right)."""
    a0, a1 = math.pi * (1 - p0), math.pi * (1 - p1)
    x0, y0 = cx + r * math.cos(a0), cy - r * math.sin(a0)
    x1, y1 = cx + r * math.cos(a1), cy - r * math.sin(a1)
    return "M%.2f %.2f A%d %d 0 0 1 %.2f %.2f" % (x0, y0, r, r, x1, y1)


def gauge(pct, col, segments=None, needle=False):
    """Half-circle gauge like HA's. pct 0..1 (None: no value). segments: [(from_frac, colour), ...]."""
    parts = ['<path d="%s" fill="none" class="gtrack" stroke="#2a313a" stroke-width="12"/>' % _arc(0, 1)]
    if needle and segments:
        for i, (f, c) in enumerate(segments):
            to = segments[i + 1][0] if i + 1 < len(segments) else 1.0
            if to > f:
                parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="12"/>' % (_arc(max(0, f), min(1, to)), c))
    elif pct is not None and pct > 0:
        parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="12"/>' % (_arc(0, min(1.0, pct)), col))
    if needle and pct is not None:
        a = math.pi * (1 - min(1.0, max(0.0, pct)))
        parts.append('<line x1="50" y1="50" x2="%.2f" y2="%.2f" class="gneedle" stroke="#e8eaed" stroke-width="3" stroke-linecap="round"/>'
                     '<circle cx="50" cy="50" r="4" class="gneedle" fill="#e8eaed"/>' % (50 + 34 * math.cos(a), 50 - 34 * math.sin(a)))
    return '<svg class="gsvg" viewBox="0 0 100 56">%s</svg>' % "".join(parts)
