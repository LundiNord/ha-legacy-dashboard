"""Home Assistant's energy dashboard and energy cards, as plain HTML and SVG.

The sources come from Home Assistant's energy settings (energy/get_prefs) and
the numbers from its long-term statistics, so they match Home Assistant's own
energy dashboard and need no setup here. Put `energy` in the `dashboards`
option for a ready-made page, or use the energy-* cards on any dashboard.
"""
from datetime import datetime, timedelta, timezone

import charts
import i18n

E = charts.E

# Home Assistant's energy colours.
GRID, RETURN, SOLAR = "#488fc2", "#8353d1", "#ff9800"
BATTERY_OUT, BATTERY_IN = "#4db6ac", "#f06292"
GAS, WATER, HEAT = "#c2453a", "#00bcd4", "#ff7043"
UNTRACKED = "#7f8a96"
METER_COLORS = {"gas": GAS, "water": WATER, "heat": HEAT}

CURRENCIES = {"EUR": "€", "USD": "$", "GBP": "£"}
# period -> (label, view path, statistics period)
PERIODS = [("today", "today", "energy", "hour"), ("yesterday", "yesterday", "energy-yesterday", "hour"),
           ("week", "week", "energy-week", "day"), ("month", "month", "energy-month", "day"),
           ("year", "year", "energy-year", "month")]


def views(lang="en"):
    """The views of the built-in Energy page: one per period. Only the first gets a tab."""
    out = []
    for period, _, path, _ in PERIODS:
        def card(t, **kw):
            return dict({"type": t, "_period": period}, **kw)
        out.append({
            "title": i18n.t(lang, "energy"), "path": path, "icon": "mdi:lightning-bolt", "show_icon_and_title": True, "type": "sections",
            "visible": period == "today", "tab_parent": PERIODS[0][2],
            "sections": [
                {"cards": [card("energy-date-selection"), card("energy-distribution"),
                           card("energy-self-sufficiency-gauge"), card("energy-solar-consumed-gauge"),
                           card("energy-grid-neutrality-gauge", grid_options={"columns": 12})]},
                {"cards": [card("energy-usage-graph", title=i18n.t(lang, "electricity_use")),
                           card("energy-solar-graph", title=i18n.t(lang, "solar_production")),
                           card("energy-gas-graph", title=i18n.t(lang, "gas")),
                           card("energy-water-graph", title=i18n.t(lang, "water"))]},
                {"cards": [card("energy-sources-table", title=i18n.t(lang, "sources")),
                           card("energy-devices-graph", title=i18n.t(lang, "devices"))]},
            ]})
    return out


# --------------------------------------------------------------------------
# Settings and statistics


OLD_TYPES = {"grid": ("electricity", "meter"), "solar": ("electricity", "production"),
             "battery": ("electricity", "storage"), "home": ("electricity", "home"),
             "gas": ("gas", "meter"), "water": ("water", "meter"), "heat": ("heat", "meter")}
OLD_DEVICES = {"device_consumption": "electricity", "device_consumption_gas": "gas",
               "device_consumption_water": "water", "device_consumption_heat": "heat"}


def ids(*stats):
    return [s for s in stats if s]


def parse_prefs(prefs):
    """Energy settings of any Home Assistant version as one simple structure.

    Newer versions send `sources` and `devices`; versions up to 2026.12 send
    `energy_sources` and `device_consumption`, and older ones list the grid
    meters in flow_from and flow_to.
    """
    out = {"grid": [], "solar": [], "battery": [], "home": [], "meters": [], "devices": [], "fixed": []}
    sources = prefs.get("sources")
    if sources is None:
        sources = []
        for s in prefs.get("energy_sources") or []:
            if s.get("type") in OLD_TYPES:
                res, typ = OLD_TYPES[s["type"]]
                sources.append(dict(s, resource=res, type=typ))
    for s in sources:
        res, typ, name = s.get("resource"), s.get("type"), s.get("name")
        if res == "electricity" and typ == "meter":
            if "flow_from" in s or "flow_to" in s:
                flows = [(f.get("stat_energy_from"), f.get("stat_cost"), None, None) for f in s.get("flow_from") or []] + \
                        [(None, None, f.get("stat_energy_to"), f.get("stat_compensation")) for f in s.get("flow_to") or []]
            else:
                flows = [(s.get("stat_energy_from"), s.get("stat_cost"), s.get("stat_energy_to"), s.get("stat_compensation"))]
            for frm, cost, to, comp in flows:
                if frm or to:
                    out["grid"].append({"from": frm, "cost": cost, "to": to, "comp": comp, "name": name})
        elif typ == "production":
            out["solar"].append({"from": s.get("stat_energy_from"), "name": name})
        elif typ == "storage":
            # A battery measured per direction counts with the sum of its directions.
            out["battery"].append({
                "out": ids(s.get("stat_energy_from")) or ids(s.get("stat_energy_to_home"), s.get("stat_energy_to_grid")),
                "in": ids(s.get("stat_energy_to")) or ids(s.get("stat_energy_from_grid"), s.get("stat_energy_from_solar")),
                "name": name})
        elif typ == "home":
            out["home"] = ids(s.get("stat_energy_to"))
        elif typ == "meter" and res in METER_COLORS and s.get("stat_energy_from"):
            out["meters"].append({"res": res, "from": s["stat_energy_from"], "cost": s.get("stat_cost"), "name": name})
    devices = prefs.get("devices")
    if devices is None:
        devices = [dict(d, resource=res) for key, res in OLD_DEVICES.items() for d in prefs.get(key) or []]
    out["devices"] = [{"res": d.get("resource"), "stat": d["stat_consumption"], "name": d.get("name"),
                       "parent": d.get("included_in_stat")} for d in devices if d.get("stat_consumption")]
    out["fixed"] = prefs.get("fixed_costs") or []
    return out


def period_range(now, period):
    """(start, end) of a period around the local time `now`; end is exclusive."""
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "yesterday":
        return day - timedelta(days=1), day
    if period == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=7)
    if period == "month":
        start = day.replace(day=1)
        return start, (start + timedelta(days=32)).replace(day=1)
    if period == "year":
        start = day.replace(month=1, day=1)
        return start, start.replace(year=start.year + 1)
    return day, day + timedelta(days=1)


def buckets(start, end, step):
    """Start of every hour, day or month in the range."""
    out = []
    d = start
    while d < end:
        out.append(d)
        if step == "hour":  # in UTC, so days with a clock change get 23 or 25 hours
            d = (d.astimezone(timezone.utc) + timedelta(hours=1)).astimezone(start.tzinfo)
        elif step == "day":
            d = d + timedelta(days=1)
        else:
            d = (d + timedelta(days=32)).replace(day=1)
    return out


FLOWS = ("used_solar", "used_grid", "used_battery", "used_total", "grid_to_battery", "battery_to_grid",
         "solar_to_battery", "solar_to_grid")


def split_flows(from_grid, to_grid, solar, to_battery, from_battery, home=None):
    """Where the energy of one hour, day or month went. Same order as Home Assistant's frontend."""
    used_total = from_grid + solar + from_battery - to_grid - to_battery
    from_grid, to_grid, solar = max(from_grid, 0), max(to_grid, 0), max(solar, 0)
    to_battery, from_battery = max(to_battery, 0), max(from_battery, 0)
    rest = max(used_total, 0)
    # More from the grid than the home used: the excess charged the battery.
    grid_to_battery = max(0, min(to_battery, from_grid - rest))
    to_battery -= grid_to_battery
    from_grid -= grid_to_battery
    solar_to_battery = min(solar, to_battery)
    to_battery -= solar_to_battery
    solar -= solar_to_battery
    solar_to_grid = min(solar, to_grid)
    to_grid -= solar_to_grid
    solar -= solar_to_grid
    battery_to_grid = min(from_battery, to_grid)
    from_battery -= battery_to_grid
    more = min(from_grid, to_battery)
    grid_to_battery += more
    from_grid -= more
    used_solar = min(rest, solar)
    rest -= used_solar
    used_battery = min(from_battery, rest)
    rest -= used_battery
    return {"used_solar": used_solar, "used_battery": used_battery, "used_grid": min(rest, from_grid),
            "used_total": used_total if home is None else max(home, 0), "grid_to_battery": grid_to_battery,
            "battery_to_grid": battery_to_grid, "solar_to_battery": solar_to_battery, "solar_to_grid": solar_to_grid}


class Energy:
    """The energy settings and numbers of one period, for one card."""

    def __init__(self, ctx, cfg):
        self.ctx = ctx
        self.period = cfg.get("_period") or "today"
        self.step = [p[3] for p in PERIODS if p[0] == self.period][0]
        self.stats = {}
        self.flows = []
        raw = ctx.data(("energy_prefs",), 600) or {}
        self.ok = bool(raw.get("prefs"))
        self.p = parse_prefs(raw.get("prefs") or {})
        info = raw.get("info") or {}
        self.cost_sensors = info.get("cost_sensors") or {}
        self.fixed_sensors = info.get("fixed_cost_sensors") or {}
        start, end = period_range(ctx.local(ctx.now), self.period)
        self.slots = buckets(start, end, self.step)
        if not self.ok:
            return
        p = self.p
        self.grid_in = ids(*[g["from"] for g in p["grid"]])
        self.grid_out = ids(*[g["to"] for g in p["grid"]])
        self.solar = ids(*[s["from"] for s in p["solar"]])
        self.bat_in = [i for b in p["battery"] for i in b["in"]]
        self.bat_out = [i for b in p["battery"] for i in b["out"]]
        for eid in self.grid_in + self.solar:
            ctx.st(eid)  # refresh the page when these change
        wanted = set(self.grid_in + self.grid_out + self.solar + self.bat_in + self.bat_out + p["home"])
        wanted.update(m["from"] for m in p["meters"])
        wanted.update(d["stat"] for d in p["devices"])
        wanted.update(ids(*[g["cost"] for g in p["grid"]] + [g["comp"] for g in p["grid"]] + [m["cost"] for m in p["meters"]]))
        wanted.update(self.cost_sensors[i] for i in list(wanted) if i in self.cost_sensors)
        wanted.update(ids(*[self.fixed_sensors.get(f.get("id")) for f in p["fixed"]]))
        if not wanted:
            return
        key = ("energy_stats", tuple(sorted(wanted)), start.isoformat(), end.isoformat(), self.step)
        data = ctx.data(key, 3600 if self.period == "yesterday" else 300) or {}
        for sid, rows in data.items():
            self.stats[sid] = {int(r["start"]): float(r["change"]) for r in rows
                               if r.get("start") is not None and r.get("change") is not None}
        cols = [self.series(i) for i in (self.grid_in, self.grid_out, self.solar, self.bat_in, self.bat_out)]
        home = self.series(p["home"]) if p["home"] else [None] * len(self.slots)
        for i in range(len(self.slots)):
            if any(c[i] is not None for c in cols):
                self.flows.append(split_flows(*[c[i] or 0 for c in cols], home=home[i]))
            else:
                self.flows.append(None)

    def series(self, stat_ids):
        """Summed change per slot; None where no statistic has a value."""
        out = []
        for d in self.slots:
            ms = int(d.timestamp() * 1000)
            vals = [self.stats[i][ms] for i in stat_ids if ms in self.stats.get(i, {})]
            out.append(sum(vals) if vals else None)
        return out

    def total(self, stat_ids):
        return sum(v for v in self.series(stat_ids) if v is not None)

    def flow(self, name):
        return sum(f[name] for f in self.flows if f)

    def flow_series(self, name):
        return [f[name] if f else None for f in self.flows]

    @property
    def has_data(self):
        return any(self.flows)

    def unit(self, res, stat_ids):
        """kWh, or m³ for gas and water measured by volume."""
        if res in ("gas", "water") and self.ctx.unit(stat_ids[0] if stat_ids else "") not in ("Wh", "kWh", "MWh", "GJ", "MJ"):
            return "m³"
        return "kWh"

    def cost(self, stat, cost_stat):
        """Cost of a meter, or None when Home Assistant doesn't track it."""
        sid = cost_stat or self.cost_sensors.get(stat)
        return self.total([sid]) if sid and sid in self.stats else None

    def money(self, v):
        cur = getattr(self.ctx.d, "currency", "") or ""
        return "%.2f %s" % (v, CURRENCIES.get(cur, cur))

    def axis(self):
        def lab(d):
            if self.step == "hour":
                return "%02d:00" % d.hour
            months = self.ctx.months()
            return months[d.month - 1] if self.step == "month" else "%d %s" % (d.day, months[d.month - 1])
        s = self.slots
        return '<div class="taxis"><span>%s</span><span>%s</span><span>%s</span></div>' % (
            lab(s[0]), lab(s[len(s) // 2]), lab(s[-1]))


def num(v):
    v = 0.0 if abs(v) < 0.005 else v
    return charts.fmt_num(v)


def title(cfg):
    return '<div class="ctitle">%s</div>' % E(cfg["title"]) if cfg.get("title") else ""


def legend(items):
    return '<div class="legend">%s</div>' % "".join(
        '<span class="lg"><i style="background:%s"></i>%s<b>%s</b></span>' % (c, E(n), E(v)) for c, n, v in items)


# --------------------------------------------------------------------------
# Cards


def date_selection_card(ctx, cfg):
    """Period buttons. Only the built-in Energy page has a view for each period."""
    if not cfg.get("_period"):
        return ""
    return '<div class="eper">%s</div>' % "".join(
        '<a class="pill%s" href="/?d=%s&amp;v=%s">%s</a>' % (
            " sel" if p == cfg["_period"] else "", E(ctx.dash), path, E(ctx.t(label))) for p, label, path, _ in PERIODS)


def node(ctx, x, y, col, icon, label, lines, label_above=False, ring=""):
    path = ctx.d.mdi.get(icon) or ctx.d.mdi["bookmark"]
    out = ['<circle cx="%d" cy="%d" r="40" class="edn" stroke="%s"/>%s' % (x, y, col, ring)]
    out.append('<path d="%s" class="edi" transform="translate(%.1f %.1f) scale(.85)"/>' % (path, x - 10.2, y - 34))
    y0 = y + (12 if len(lines) == 1 else 5)
    for i, (text, c) in enumerate(lines):
        out.append('<text x="%d" y="%d" font-size="%d" text-anchor="middle" class="edv"%s>%s</text>' % (
            x, y0 + i * 17, 14 if len(lines) == 1 else 12, ' style="fill:%s"' % c if c else "", E(text)))
    out.append('<text x="%d" y="%d" font-size="14" text-anchor="middle" class="edl">%s</text>' % (
        x, y - 47 if label_above else y + 57, E(label)))
    return "".join(out)


def flow_line(p0, p1, p2, p3, value, col, t=0.5):
    """A curve between two circles, with an arrow (at 0..1 along it) in the direction the energy went."""
    d = "M%g %gC%g %g %g %g %g %g" % (p0 + p1 + p2 + p3)
    if value < 0.005:
        return '<path d="%s" class="edf"/>' % d
    u = 1 - t
    mx, my = [u ** 3 * p0[i] + 3 * u * u * t * p1[i] + 3 * u * t * t * p2[i] + t ** 3 * p3[i] for i in (0, 1)]
    dx, dy = [u * u * (p1[i] - p0[i]) + 2 * u * t * (p2[i] - p1[i]) + t * t * (p3[i] - p2[i]) for i in (0, 1)]
    n = max((dx * dx + dy * dy) ** 0.5, 0.01)
    dx, dy = dx / n * 6, dy / n * 6
    return ('<path d="%s" fill="none" stroke="%s" stroke-width="2"/><polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="%s"/>') % (
        d, col, mx + dx, my + dy, mx - dx - dy, my - dy + dx, mx - dx + dy, my - dy - dx, col)


def kwh(v):
    """Short enough for a circle."""
    if abs(v) >= 1000:
        return "%.1f MWh" % (v / 1000.0)
    return ("%.1f kWh" if abs(v) < 100 else "%.0f kWh") % v


def distribution_card(ctx, cfg):
    en = Energy(ctx, cfg)
    if not en.ok:
        # While the settings are still loading the card renders again right after.
        return '<div class="card note">%s</div>' % E(ctx.t("no_setup"))
    gas = [m["from"] for m in en.p["meters"] if m["res"] == "gas"]
    water = [m["from"] for m in en.p["meters"] if m["res"] == "water"]
    top, bottom = bool(en.solar or gas), bool(en.p["battery"] or water)
    gx, mx, hx, ty, my, by = 50, 160, 270, 62, 180, 298
    out = []
    f = en.flow
    if en.solar:
        out.append(flow_line((168, 101), (168, 172), (195, 172), (231, 172), f("used_solar"), SOLAR))
        if en.grid_out:
            out.append(flow_line((152, 101), (152, 172), (125, 172), (89, 172), f("solar_to_grid"), RETURN))
    if en.grid_in:
        out.append(flow_line((90, my), (130, my), (190, my), (230, my), f("used_grid"), GRID))
    if en.p["battery"]:
        out.append(flow_line((168, 259), (168, 188), (195, 188), (231, 188), f("used_battery"), BATTERY_OUT))
        if en.solar:
            out.append(flow_line((mx, 102), (mx, 150), (mx, 210), (mx, 258), f("solar_to_battery"), BATTERY_IN, 0.25))
        if en.grid_in or en.grid_out:
            to_grid, from_grid = f("battery_to_grid"), f("grid_to_battery")
            if to_grid > from_grid:
                out.append(flow_line((152, 259), (152, 188), (125, 188), (89, 188), to_grid, RETURN))
            else:
                out.append(flow_line((89, 188), (125, 188), (152, 188), (152, 259), from_grid, BATTERY_IN))
    if gas:
        v = en.total(gas)
        out.append(flow_line((hx, 102), (hx, 115), (hx, 125), (hx, 140), v, GAS))
        out.append(node(ctx, hx, ty, GAS, "fire", ctx.t("gas"), [("%s %s" % (num(v), en.unit("gas", gas)), "")], True))
    if water:
        v = en.total(water)
        out.append(flow_line((hx, 258), (hx, 245), (hx, 235), (hx, 220), v, WATER))
        out.append(node(ctx, hx, by, WATER, "water", ctx.t("water"), [("%s %s" % (num(v), en.unit("water", water)), "")]))
    if en.solar:
        out.append(node(ctx, mx, ty, SOLAR, "solar-power", ctx.t("solar"), [(kwh(en.total(en.solar)), "")], True))
    if en.grid_in or en.grid_out:
        lines = [("→ " + kwh(en.total(en.grid_in)), GRID)] if en.grid_in else []
        if en.grid_out:
            lines.insert(0, ("← " + kwh(en.total(en.grid_out)), RETURN))
        out.append(node(ctx, gx, my, GRID, "transmission-tower", ctx.t("grid"), lines))
    if en.p["battery"]:
        out.append(node(ctx, mx, by, BATTERY_OUT, "battery-high", ctx.t("battery"), [
            ("↓ " + kwh(en.total(en.bat_in)), BATTERY_IN), ("↑ " + kwh(en.total(en.bat_out)), BATTERY_OUT)]))
    # The home's ring shows where its energy came from.
    parts = [(f("used_solar"), SOLAR), (f("used_battery"), BATTERY_OUT), (f("used_grid"), GRID)]
    whole = sum(v for v, _ in parts)
    ring, done, round_ = "", 0.0, 2 * 3.14159265 * 40
    for v, col in parts:
        if whole > 0 and v > 0:
            ring += ('<circle cx="%d" cy="%d" r="40" fill="none" stroke="%s" stroke-width="4" stroke-dasharray="%.2f %.2f" '
                     'transform="rotate(%.2f %d %d)"/>') % (hx, my, col, v / whole * round_, round_, done * 360 - 90, hx, my)
            done += v / whole
    out.append(node(ctx, hx, my, "#6f7883", "home", "" if water else ctx.t("home"), [(kwh(f("used_total")), "")], ring=ring))
    y0, y1 = 0 if top else 132, 364 if bottom else 246
    link = ""
    if cfg.get("link_dashboard") and "energy" in ctx.d.allowed_dashboards:
        link = '<a class="elink" href="/?d=energy">%s</a>' % E(ctx.t("energy_dashboard"))
    note = "" if en.has_data else '<div class="chart empty">%s</div>' % E(ctx.t("no_data_period"))
    return '<div class="card energy">%s<svg class="edist" viewBox="0 %d 320 %d">%s</svg>%s%s</div>' % (
        title(cfg), y0, y1 - y0, "".join(out), note, link)


def usage_graph_card(ctx, cfg):
    en = Energy(ctx, cfg)
    if not en.ok:
        return ""
    ups = [("from_solar", SOLAR, "used_solar", en.solar), ("from_battery", BATTERY_OUT, "used_battery", en.p["battery"]),
           ("from_grid", GRID, "used_grid", en.grid_in)]
    series = [(col, en.flow_series(k)) for _, col, k, on in ups if on]
    items = [(col, ctx.t(n), num(en.flow(k)) + " kWh") for n, col, k, on in ups if on]
    for n, col, stat in (("to_grid", RETURN, en.grid_out), ("to_battery", BATTERY_IN, en.bat_in)):
        if stat:
            series.append((col, [None if v is None else -v for v in en.series(stat)]))
            items.append((col, ctx.t(n), num(en.total(stat)) + " kWh"))
    if not series:
        return ""
    return '<div class="card history">%s%s%s%s</div>' % (
        title(cfg), legend(items), charts.stacked_chart(series, "kWh"), en.axis())


def simple_graph(en, cfg, sources, unit, cols):
    """One stacked bar chart of [(name, statistic)]."""
    series, items = [], []
    for i, (name, sid) in enumerate(sources):
        col = cols[i % len(cols)]
        series.append((col, en.series([sid])))
        items.append((col, name, "%s %s" % (num(en.total([sid])), unit)))
    return '<div class="card history">%s%s%s%s</div>' % (
        title(cfg), legend(items), charts.stacked_chart(series, unit), en.axis())


def solar_graph_card(ctx, cfg):
    en = Energy(ctx, cfg)
    if not en.ok or not en.solar:
        return ""
    return simple_graph(en, cfg, [(ctx.name(s["from"], s["name"]), s["from"]) for s in en.p["solar"]], "kWh",
                        [SOLAR, "#ffc107", "#e65100", "#ffcc80"])


def meter_graph(res, cols):
    def card(ctx, cfg):
        en = Energy(ctx, cfg)
        meters = [m for m in en.p["meters"] if m["res"] == res]
        if not meters:
            return ""
        return simple_graph(en, cfg, [(ctx.name(m["from"], m["name"]), m["from"]) for m in meters],
                            en.unit(res, [meters[0]["from"]]), cols)
    return card


def sources_table_card(ctx, cfg):
    en = Energy(ctx, cfg)
    if not en.ok:
        return ""
    kinds = cfg.get("types")
    want = lambda k: not kinds or k in kinds  # noqa: E731
    rows = []  # colour, name, amount, cost
    if want("solar"):
        for s in en.p["solar"]:
            rows.append((SOLAR, ctx.name(s["from"], s["name"]), num(en.total([s["from"]])) + " kWh", None))
    if want("battery"):
        for b in en.p["battery"]:
            for col, stat, what, sign in ((BATTERY_OUT, b["out"], "out", 1), (BATTERY_IN, b["in"], "in", -1)):
                if stat:
                    name = "%s: %s" % (b["name"] or "Battery", what) if b["name"] or len(stat) > 1 else ctx.name(stat[0])
                    rows.append((col, name, num(sign * en.total(stat)) + " kWh", None))
    if want("grid"):
        for g in en.p["grid"]:
            for col, stat, cost, sign, what in ((GRID, g["from"], g["cost"], 1, "import"), (RETURN, g["to"], g["comp"], -1, "export")):
                if stat:
                    c = en.cost(stat, cost)
                    name = "%s: %s" % (g["name"], what) if g["name"] else ctx.name(stat)
                    rows.append((col, name, num(sign * en.total([stat])) + " kWh", None if c is None else sign * c))
    for m in en.p["meters"]:
        if want(m["res"]):
            rows.append((METER_COLORS[m["res"]], ctx.name(m["from"], m["name"]),
                         "%s %s" % (num(en.total([m["from"]])), en.unit(m["res"], [m["from"]])), en.cost(m["from"], m["cost"])))
    for f in en.p["fixed"]:
        sid = en.fixed_sensors.get(f.get("id"))
        res = f.get("resource") or f.get("type")
        if sid in en.stats and want("grid" if res == "electricity" else res):
            rows.append((UNTRACKED, f.get("name") or ctx.t("fixed_cost"), "", en.total([sid])))
    if not rows:
        return ""
    costs = [r[3] for r in rows if r[3] is not None]
    body = "".join('<tr><td><i class="edot" style="background:%s"></i>%s</td><td class="r">%s</td>%s</tr>' % (
        col, E(name), E(amount), "" if not costs else '<td class="r">%s</td>' % (E(en.money(c)) if c is not None else ""))
        for col, name, amount, c in rows)
    if costs:
        body += '<tr class="tot"><td>Total</td><td></td><td class="r">%s</td></tr>' % E(en.money(sum(costs)))
    return '<div class="card history">%s<table class="etab">%s</table></div>' % (title(cfg), body)


def device_rows(en):
    """[(name, statistic, kWh)] of the electricity devices, biggest first."""
    rows = [(en.ctx.name(d["stat"], d["name"]), d, en.total([d["stat"]])) for d in en.p["devices"]
            if d["res"] == "electricity"]
    return sorted(rows, key=lambda r: -r[2])


def devices_graph_card(ctx, cfg):
    en = Energy(ctx, cfg)
    rows = device_rows(en)
    if cfg.get("max_devices"):
        rows = rows[:int(cfg["max_devices"])]
    if not rows:
        return ""
    top = max(max(r[2] for r in rows), 0.001)
    return '<div class="card history">%s%s</div>' % (title(cfg), "".join(
        '<div class="edev"><div class="edh"><span class="edname">%s</span><b>%s kWh</b></div>'
        '<div class="edbar"><span style="width:%.1f%%;background:%s"></span></div></div>' % (
            E(name), num(v), max(0.0, v / top * 100), charts.color(i)) for i, (name, _, v) in enumerate(rows)))


def devices_detail_card(ctx, cfg):
    en = Energy(ctx, cfg)
    rows = device_rows(en)
    if not rows:
        return ""
    known = set(d["stat"] for _, d, _ in rows)
    # A device that is part of another one (a plug behind a meter) would count twice.
    rows = [r for r in rows if r[1]["parent"] not in known][:int(cfg.get("max_devices") or 10)]
    series, items = [], []
    for i, (name, d, v) in enumerate(rows):
        series.append((charts.color(i), en.series([d["stat"]])))
        items.append((charts.color(i), name, num(v) + " kWh"))
    rest = []
    for i, used in enumerate(en.flow_series("used_total")):
        rest.append(None if used is None else max(0.0, used - sum(s[1][i] or 0 for s in series)))
    series.append((UNTRACKED, rest))
    items.append((UNTRACKED, ctx.t("untracked"), num(sum(v or 0 for v in rest)) + " kWh"))
    return '<div class="card history">%s%s%s%s</div>' % (
        title(cfg), legend(items), charts.stacked_chart(series, "kWh"), en.axis())


def gauge_html(pct, col, value, label, segments=None):
    return '<div class="card gauge">%s<div class="gval">%s</div><div class="gname egl">%s</div></div>' % (
        charts.gauge(pct, col, segments, bool(segments)), value, E(label))


def percent_gauge(v, label):
    if v is None:
        return gauge_html(None, GRID, "–", label)
    col = "#43a047" if v >= 75 else "#9ccc65" if v >= 50 else "#f9a825" if v >= 25 else "#e53935"
    return gauge_html(v / 100.0, col, "%d<small> %%</small>" % round(v), label)


def self_sufficiency_card(ctx, cfg):
    en = Energy(ctx, cfg)
    if not en.ok or not en.grid_in or not (en.solar or en.p["battery"]):
        return ""
    used = en.flow("used_total")
    v = max(0.0, min(100.0, (1 - en.total(en.grid_in) / used) * 100)) if used > 0 else None
    return percent_gauge(v, ctx.t("self_sufficient"))


def solar_consumed(flows):
    """Share of the solar energy used at home, in percent.

    Like Home Assistant: energy that went through the battery counts where it
    ended up, and the battery gives back what was stored last first.
    """
    used = returned = 0.0
    store = []  # [is_solar, kWh]

    def drain(amount):
        solar = 0.0
        while amount > 1e-9 and store:
            take = min(amount, store[-1][1])
            if store[-1][0]:
                solar += take
            store[-1][1] -= take
            amount -= take
            if store[-1][1] <= 1e-9:
                store.pop()
        return solar

    for f in flows:
        if not f:
            continue
        used += f["used_solar"]
        returned += f["solar_to_grid"]
        if f["grid_to_battery"] > 0:
            store.append([False, f["grid_to_battery"]])
        if f["solar_to_battery"] > 0:
            store.append([True, f["solar_to_battery"]])
        used += drain(f["used_battery"])
        returned += drain(f["battery_to_grid"])
    return used / (used + returned) * 100 if used + returned > 0 else None


def solar_consumed_card(ctx, cfg):
    en = Energy(ctx, cfg)
    if not en.ok or not en.solar or not en.grid_out:
        return ""
    return percent_gauge(solar_consumed(en.flows), ctx.t("solar_used_home"))


def grid_neutrality_card(ctx, cfg):
    en = Energy(ctx, cfg)
    if not en.ok or not en.grid_in or not en.grid_out:
        return ""
    got, gave = en.total(en.grid_in), en.total(en.grid_out)
    if not en.has_data or max(got, gave) <= 0:
        return gauge_html(None, GRID, "–", ctx.t("net_from_grid"))
    v = 1 - gave / got if got >= gave else got / gave - 1  # -1 only returned .. 1 only used
    return gauge_html((v + 1) / 2, GRID, "%s<small> kWh</small>" % num(abs(got - gave)),
                      ctx.t("net_from_grid") if got >= gave else ctx.t("net_to_grid"), [(0.0, RETURN), (0.5, GRID)])


CARDS = {
    "energy-date-selection": date_selection_card, "energy-distribution": distribution_card,
    "energy-usage-graph": usage_graph_card, "energy-solar-graph": solar_graph_card,
    "energy-gas-graph": meter_graph("gas", [GAS, "#e57368", "#8e2a21"]),
    "energy-water-graph": meter_graph("water", [WATER, "#4dd0e1", "#00838f"]),
    "energy-sources-table": sources_table_card, "energy-devices-graph": devices_graph_card,
    "energy-devices-detail-graph": devices_detail_card,
    "energy-self-sufficiency-gauge": self_sufficiency_card, "energy-solar-consumed-gauge": solar_consumed_card,
    "energy-grid-neutrality-gauge": grid_neutrality_card,
}
COLUMNS = {"energy-self-sufficiency-gauge": 6, "energy-solar-consumed-gauge": 6, "energy-grid-neutrality-gauge": 6}
SIZES = {"energy-distribution": 7, "energy-date-selection": 1, "energy-usage-graph": 5, "energy-solar-graph": 5,
         "energy-sources-table": 5, "energy-devices-graph": 6, "energy-devices-detail-graph": 6}
