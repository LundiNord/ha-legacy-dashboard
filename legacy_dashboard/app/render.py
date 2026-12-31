"""Turn a Lovelace dashboard config into plain HTML that old browsers can show.

Everything is rendered here, on the server. The page only needs HTML forms and
flexbox CSS; app.js (ES5) adds live refresh on top. Buttons are forms that POST
an action id to /do. The id is a hash of the action the server rendered, so a
client can only run actions that are on a dashboard.
"""
import colorsys
import hashlib
import html
import json
import math
import re
import time
from datetime import datetime, timedelta, timezone

import charts
import energy
import i18n

E = charts.E

TOGGLE_DOMAINS = {"light", "switch", "fan", "input_boolean", "automation", "group",
                  "humidifier", "siren", "cover", "valve"}
RUN_DOMAINS = {"scene": ("turn_on", "activate"), "script": ("turn_on", "run"),
               "button": ("press", "press"), "input_button": ("press", "press")}
ON_STATES = {"on", "open", "opening", "closing", "playing", "home", "unlocked", "cleaning",
             "returning", "heat", "cool", "heat_cool", "auto", "dry", "fan_only", "run",
             "running", "armed_home", "armed_away", "armed_night", "armed_vacation",
             "armed_custom_bypass", "triggered"}

DOMAIN_ICONS = {
    "light": ("lightbulb", "lightbulb-outline"), "switch": ("toggle-switch-variant", "toggle-switch-variant-off"),
    "fan": ("fan", "fan-off"), "input_boolean": ("check-circle-outline", "close-circle-outline"),
    "automation": ("robot", "robot-off"), "script": "script-text", "scene": "palette",
    "button": "gesture-tap-button", "input_button": "gesture-tap-button", "person": "account",
    "device_tracker": "account", "sun": "white-balance-sunny", "climate": "thermostat",
    "cover": ("window-shutter-open", "window-shutter"), "lock": ("lock-open-variant", "lock"),
    "media_player": "speaker", "vacuum": "robot-vacuum", "camera": "video",
    "alarm_control_panel": ("shield-home", "shield-off"), "todo": "clipboard-list",
    "calendar": "calendar", "number": "ray-vertex", "input_number": "ray-vertex",
    "select": "format-list-bulleted", "input_select": "format-list-bulleted",
    "update": "package-up", "event": "eye-check", "image": "image", "siren": "bullhorn",
    "zone": "map-marker-radius", "timer": "timer-outline", "counter": "counter",
    "input_text": "form-textbox", "input_datetime": "calendar-clock", "time": "clock-outline",
    "binary_sensor": ("checkbox-marked-circle", "radiobox-blank"), "sensor": "eye",
}
SENSOR_DC_ICONS = {  # as in Home Assistant's sensor/icons.json
    "absolute_humidity": "water-opacity", "apparent_power": "flash", "aqi": "air-filter", "area": "texture-box",
    "atmospheric_pressure": "thermometer-lines", "battery": "battery",
    "blood_glucose_concentration": "spoon-sugar", "carbon_dioxide": "molecule-co2",
    "carbon_monoxide": "molecule-co", "conductivity": "sprout-outline", "current": "current-ac",
    "data_rate": "transmission-tower", "data_size": "database", "date": "calendar",
    "distance": "arrow-left-right", "duration": "progress-clock", "energy": "lightning-bolt",
    "energy_storage": "car-battery", "enum": "eye", "frequency": "sine-wave", "gas": "meter-gas",
    "humidity": "water-percent", "illuminance": "brightness-5", "irradiance": "sun-wireless",
    "moisture": "water-percent", "monetary": "cash", "nitrogen_dioxide": "molecule",
    "nitrogen_monoxide": "molecule", "nitrous_oxide": "molecule", "ozone": "molecule", "ph": "ph",
    "pm1": "molecule", "pm10": "molecule", "pm25": "molecule", "pm4": "molecule", "power": "flash",
    "power_factor": "angle-acute", "precipitation": "weather-rainy",
    "precipitation_intensity": "weather-pouring", "pressure": "gauge", "radon": "radioactive",
    "reactive_energy": "lightning-bolt", "reactive_power": "flash", "signal_strength": "wifi",
    "sound_pressure": "ear-hearing", "speed": "speedometer", "sulphur_dioxide": "molecule",
    "temperature": "thermometer", "temperature_delta": "thermometer", "timestamp": "clock",
    "uptime": "clock-start", "volatile_organic_compounds": "molecule",
    "volatile_organic_compounds_parts": "molecule", "voltage": "sine-wave", "volume": "car-coolant-level",
    "volume_flow_rate": "pipe-valve", "volume_storage": "storage-tank", "water": "water", "weight": "weight",
    "wind_direction": "compass-rose", "wind_speed": "weather-windy",
}
BINARY_DC_ICONS = {
    "door": ("door-open", "door-closed"), "garage_door": ("garage-open", "garage"),
    "window": ("window-open", "window-closed"), "motion": ("motion-sensor", "motion-sensor-off"),
    "occupancy": ("home", "home-outline"), "presence": ("home", "home-outline"),
    "connectivity": ("check-network-outline", "close-network-outline"),
    "power": ("power-plug", "power-plug-off"), "plug": ("power-plug", "power-plug-off"),
    "moisture": ("water", "water-off"), "problem": ("alert-circle", "check-circle"),
    "lock": ("lock-open", "lock"), "battery": ("battery-outline", "battery"),
    "running": ("play", "stop"), "smoke": ("smoke-detector-variant-alert", "smoke-detector-variant"),
}
WEATHER_ICONS = {
    "clear-night": "weather-night", "cloudy": "weather-cloudy", "exceptional": "alert-circle-outline",
    "fog": "weather-fog", "hail": "weather-hail", "lightning": "weather-lightning",
    "lightning-rainy": "weather-lightning-rainy", "partlycloudy": "weather-partly-cloudy",
    "pouring": "weather-pouring", "rainy": "weather-rainy", "snowy": "weather-snowy",
    "snowy-rainy": "weather-snowy-rainy", "sunny": "weather-sunny", "windy": "weather-windy",
    "windy-variant": "weather-windy-variant",
}
# Default widths (of 12) in a sections view, roughly what HA uses.
# Domains whose state is the time of the last event.
TIMESTAMP_DOMAINS = {"image", "button", "input_button", "scene", "event", "notify", "conversation", "tts", "stt"}

DEFAULT_COLUMNS = {"tile": 6, "button": 3, "sensor": 6, "entity": 6, "light": 6, "gauge": 6}
DEFAULT_COLUMNS.update(energy.COLUMNS)

# HA's named colours (frontend ha-style), tuned a little for a dark page.
NAMED_COLORS = {
    "primary": (3, 169, 244), "accent": (255, 152, 0), "red": (244, 67, 54), "pink": (233, 30, 99),
    "purple": (146, 107, 199), "deep-purple": (110, 65, 171), "indigo": (63, 81, 181),
    "blue": (33, 150, 243), "light-blue": (3, 169, 244), "cyan": (0, 188, 212), "teal": (0, 150, 136),
    "green": (76, 175, 80), "light-green": (139, 195, 74), "lime": (205, 220, 57),
    "yellow": (255, 235, 59), "amber": (255, 193, 7), "orange": (255, 152, 0),
    "deep-orange": (255, 111, 34), "brown": (121, 85, 72), "light-grey": (189, 189, 189),
    "grey": (158, 158, 158), "dark-grey": (96, 96, 96), "blue-grey": (96, 125, 139),
    "black": (0, 0, 0), "white": (255, 255, 255), "disabled": (189, 189, 189),
}
# Colours that HA only has as theme variables, such as var(--info-color).
VAR_COLORS = {"info": (3, 155, 229), "success": (67, 160, 71), "warning": (255, 166, 0), "error": (219, 68, 55)}


def color_rgb(value):
    """'green', '#4caf50', '#4cf', rgb(a)(), hsl(a)() or [r, g, b] -> (r, g, b), or None."""
    if isinstance(value, (list, tuple)) and len(value) == 3:
        return tuple(int(v) for v in value)
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    if v in NAMED_COLORS:
        return NAMED_COLORS[v]
    m = re.match(r"^var\(\s*--([a-z-]+)-color\s*(?:,\s*(.+))?\)$", v)
    if m:
        return VAR_COLORS.get(m.group(1)) or NAMED_COLORS.get(m.group(1)) or color_rgb(m.group(2))
    m = re.match(r"^#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$", v)
    if m:
        h = m.group(1)
        if len(h) <= 4:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))   # alpha ignored
    m = re.match(r"^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*[\d.]+%?\s*)?\)$", v)
    if m:
        return tuple(min(255, int(x)) for x in m.groups())
    m = re.match(r"^hsla?\(\s*([\d.]+)(?:deg)?\s*,\s*([\d.]+)%\s*,\s*([\d.]+)%\s*(?:,\s*[\d.]+%?\s*)?\)$", v)
    if m:
        hh, ss, ll = (float(x) for x in m.groups())
        return tuple(int(round(c * 255)) for c in colorsys.hls_to_rgb((hh % 360) / 360.0, min(ll, 100) / 100.0, min(ss, 100) / 100.0))
    return None


# Month and day names live in i18n, per language.


def h12(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:12]


def humanize(s):
    s = str(s).replace("_", " ")
    return s[:1].upper() + s[1:]


def parse_dt(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def rel_text(seconds, lang="en"):
    """Same wording as relText() in app.js."""
    s = abs(seconds)
    if s < 60:
        return i18n.t(lang, "now")
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if s >= size:
            n = int(round(s / size)) if size == 60 else int(s // size)
            break
    word = "%d %s" % (n, i18n.t(lang, unit if n == 1 else unit + "s"))
    return i18n.t(lang, "in_fmt" if seconds > 0 else "ago_fmt", word)


class Ctx:
    """One render pass. Collects used entities, actions, images and missing data."""

    def __init__(self, data, dash, view_path, more=None):
        self.d = data
        self.more = more  # the entity whose panel is open, or the chosen media player
        self.dash = dash
        self.view_path = view_path
        self.used = set()
        self.missing = set()
        self.actions = {}
        self.images = {}
        self.slides = {}
        self.now = datetime.now(timezone.utc)
        self.lang = i18n.normalize(self.d.opts.get("language"))

    # words --------------------------------------------------------------
    def t(self, key, *args):
        """One of the app's own strings, in the dashboard's language."""
        return i18n.t(self.lang, key, *args)

    def days(self):
        return i18n.short_days(self.lang)

    def months(self):
        return i18n.short_months(self.lang)

    # data access -------------------------------------------------------
    def st(self, eid):
        if not eid:
            return None
        self.used.add(eid)
        return self.d.states.get(eid)

    def state(self, eid):
        s = self.st(eid)
        return s["state"] if s else "unavailable"

    def attrs(self, eid):
        s = self.st(eid)
        return s["attributes"] if s else {}

    def reg(self, eid):
        return self.d.registry.get(eid) or {}

    def tr(self, key):
        return self.d.translations.get(key)

    def need(self, key):
        """Data not cached yet: the server fetches it and renders again."""
        self.missing.add(key)

    # actions / images --------------------------------------------------
    def action(self, act):
        aid = h12(act)
        self.actions[aid] = act
        return aid

    def image(self, path):
        if isinstance(path, dict):  # a picture chosen in Home Assistant's editor
            path = path.get("media_content_id")
        if not path:
            return ""
        path = re.sub(r"^media-source://image_upload/([^/?#]+)$", r"/api/image/serve/\1/original", str(path))
        if path.startswith("http://") or path.startswith("https://"):
            return path
        iid = h12(path)
        self.images[iid] = path
        return "/img/" + iid

    def data(self, key, ttl):
        """History, statistics, calendar or logbook data; fetched again after ttl seconds."""
        if key not in self.d.data or time.time() - self.d.data_time.get(key, 0) > ttl:
            self.need(("data",) + key)
        return self.d.data.get(key)

    def more_href(self, eid):
        return "/?d=%s&v=%s&e=%s" % (self.dash, self.view_path, eid)

    def close_href(self):
        return "/?d=%s&v=%s" % (self.dash, self.view_path)

    # formatting --------------------------------------------------------
    def local(self, d):
        return d.astimezone(self.d.tz)

    def name(self, eid, override=None):
        """The entity's name, or a card's own `name`: text, or Home Assistant's
        list of parts, such as [{type: area}, {type: text, text: "x"}]."""
        if isinstance(override, (dict, list)):
            override = self.name_parts(eid, override)
        if override:
            return str(override)
        a = self.attrs(eid)
        return a.get("friendly_name") or eid

    def name_parts(self, eid, items):
        reg = self.reg(eid)
        dev = self.d.devices.get(reg.get("device_id")) or {}
        area = self.d.entity_area(eid)
        parts = {
            "entity": reg.get("name") or reg.get("original_name"),
            "device": dev.get("name_by_user") or dev.get("name"),
            "area": self.d.area_names.get(area),
            "floor": self.d.floor_names.get(area),
        }
        if not reg:
            parts["entity"] = self.attrs(eid).get("friendly_name")
        items = [{"type": "text", "text": i} if isinstance(i, str) else i for i in (items if isinstance(items, list) else [items])]
        items = [i for i in items if isinstance(i, dict)]
        # An entity without a name of its own is named after its device.
        if not parts["entity"] and not any(i.get("type") == "device" for i in items):
            parts["entity"] = parts["device"]
        out = [i.get("text") if i.get("type") == "text" else parts.get(i.get("type")) for i in items]
        return " ".join(str(x) for x in out if x)

    def unit(self, eid):
        return self.attrs(eid).get("unit_of_measurement") or ""

    def fmt_number(self, eid, raw):
        try:
            v = float(raw)
        except (TypeError, ValueError):
            return None
        opts = (self.reg(eid).get("options") or {}).get("sensor") or {}
        prec = opts.get("display_precision")
        if prec is None:
            prec = opts.get("suggested_display_precision")
        if prec is not None:
            return self.group_digits("%.*f" % (int(prec), v))
        return self.group_digits(str(raw))

    def group_digits(self, text):
        """1535.76 -> 1,535.76, as Home Assistant does in English."""
        if not str(self.d.opts.get("language") or "en").startswith("en"):
            return text
        m = re.match(r"^(-?)(\d{4,})(\.\d+)?$", text)
        return "%s%s%s" % (m.group(1), "{:,}".format(int(m.group(2))), m.group(3) or "") if m else text

    def tstate(self, eid, state=None):
        """Translated state text, without unit."""
        if state is None:
            state = self.state(eid)
        dom = eid.split(".")[0]
        if state in ("unavailable", "unknown"):
            return self.t("unavailable") if state == "unavailable" else self.t("unknown")
        reg = self.reg(eid)
        keys = []
        if reg.get("translation_key") and reg.get("platform"):
            keys.append("component.%s.entity.%s.%s.state.%s" % (reg["platform"], dom, reg["translation_key"], state))
        dc = self.attrs(eid).get("device_class")
        if dc:
            keys.append("component.%s.entity_component.%s.state.%s" % (dom, dc, state))
        keys.append("component.%s.entity_component._.state.%s" % (dom, state))
        for k in keys:
            v = self.tr(k)
            if v:
                return v
        return humanize(state)

    def state_html(self, eid, attribute=None):
        """State with unit; timestamps become live relative times."""
        st = self.st(eid)
        if not st:
            return self.t("not_found")
        if attribute:
            v = st["attributes"].get(attribute)
            return E("" if v is None else str(v))
        s = st["state"]
        a = st["attributes"]
        dom = eid.split(".")[0]
        dc = a.get("device_class")
        if dom == "sensor" and dc == "timestamp" and s not in ("unknown", "unavailable"):
            d = parse_dt(s)
            if d:
                return self.rel_html(d)
        if dom in TIMESTAMP_DOMAINS and s not in ("unknown", "unavailable"):
            d = parse_dt(s)
            if d:
                return self.rel_html(d)
        if dom == "sensor" and dc == "date" and s not in ("unknown", "unavailable"):
            try:
                d = datetime.strptime(s, "%Y-%m-%d")
                return "%s %d %s" % (self.days()[d.weekday()], d.day, self.months()[d.month - 1])
            except ValueError:
                pass
        if dom in ("sensor", "number", "input_number") and "options" not in a:
            n = self.fmt_number(eid, s)
            if n is not None:
                u = self.unit(eid)
                return E(n + ("" if not u else ("" if u == "%" else " ") + u))
        text = self.tstate(eid, s)
        if dom == "light" and s == "on" and a.get("brightness"):
            text += " · %d%%" % round(a["brightness"] / 2.55)
        if dom == "climate" and a.get("current_temperature") is not None:
            text += " · %s °" % a["current_temperature"]
        if dom == "weather" and a.get("temperature") is not None:
            text += " · %s %s" % (a["temperature"], a.get("temperature_unit", ""))
        if dom == "cover" and a.get("current_position") is not None and s == "open":
            text += " · %s%%" % a["current_position"]
        if dom == "media_player" and s in ("playing", "paused") and a.get("media_title"):
            text += " · " + " – ".join(x for x in (a.get("media_title"), a.get("media_artist")) if x)
        return E(text)

    def value_html(self, eid, attribute=None):
        """Big value with a smaller unit, like HA's entity and sensor cards."""
        st = self.st(eid)
        if st and not attribute and eid.split(".")[0] in ("sensor", "number", "input_number") \
                and "options" not in st["attributes"] and st["attributes"].get("device_class") not in ("timestamp", "date"):
            n = self.fmt_number(eid, st["state"])
            if n is not None:
                u = self.unit(eid)
                return E(n) + ('<small>%s</small>' % E((" " if u != "%" else "") + u) if u else "")
        return self.state_html(eid, attribute)

    def rel_html(self, d):
        secs = (d - self.now).total_seconds()
        return '<span class="rt" data-t="%d">%s</span>' % (int(d.timestamp()), E(rel_text(secs, self.lang)))

    def is_on(self, eid):
        return self.state(eid) in ON_STATES

    def icon(self, eid=None, override=None, state=None):
        name = override
        if not name and eid:
            name = self.reg(eid).get("icon") or self.attrs(eid).get("icon")
        if not name and eid:
            name = self.default_icon(eid, state)
        path = self.d.mdi.get(name.split(":", 1)[-1]) if name and name.startswith("mdi:") else None
        if not path and eid:  # e.g. hue:bulb-... icons: only MDI is bundled
            path = self.d.mdi.get(self.default_icon(eid, state))
        if not path:
            path = self.d.mdi.get((name or "").split(":", 1)[-1]) or self.d.mdi["bookmark"]
        return '<svg class="ic" viewBox="0 0 24 24"><path d="%s"/></svg>' % path

    def default_icon(self, eid, state=None):
        dom = eid.split(".")[0]
        st = state if state is not None else self.state(eid)
        a = self.attrs(eid)
        dc = a.get("device_class")
        reg = self.reg(eid)
        ti = self.d.icons.get((reg.get("platform"), dom, reg.get("translation_key")))
        if ti and ((ti.get("state") or {}).get(st) or ti.get("default")):
            return (ti.get("state") or {}).get(st) or ti.get("default")
        if dom == "weather":
            return WEATHER_ICONS.get(st, "weather-cloudy")
        if dom == "binary_sensor" and dc in BINARY_DC_ICONS:
            on, off = BINARY_DC_ICONS[dc]
            return on if st == "on" else off
        if dom == "sensor" and dc == "battery":
            return battery_icon(st)
        if dom == "sensor" and dc in SENSOR_DC_ICONS:
            return SENSOR_DC_ICONS[dc]
        if dom == "sun":
            return "white-balance-sunny" if st == "above_horizon" else "weather-night"
        if dom == "person" or dom == "device_tracker":
            return "account" if st == "home" else "account-arrow-right"
        ic = DOMAIN_ICONS.get(dom, "bookmark")
        if isinstance(ic, tuple):
            return ic[0] if st in ON_STATES or st == "unlocked" else ic[1]
        return ic


def battery_icon(state):
    """Battery icon that shows the level, like Home Assistant's."""
    try:
        level = float(state)
        tens = int(round(level / 10.0)) * 10
    except (TypeError, ValueError, OverflowError):  # also "nan" and "inf"
        return "battery-unknown"
    if level <= 5:
        return "battery-alert-variant-outline"
    return "battery" if tens >= 100 else "battery-%d" % max(10, tens)


# --------------------------------------------------------------------------
# Actions


def entity_toggle_action(ctx, eid):
    dom = eid.split(".")[0]
    if dom in TOGGLE_DOMAINS:
        return {"domain": "homeassistant" if dom == "group" else dom, "service": "toggle", "target": {"entity_id": eid}}
    if dom in RUN_DOMAINS:
        return {"domain": dom, "service": RUN_DOMAINS[dom][0], "target": {"entity_id": eid}}
    if dom == "lock":
        return {"domain": "lock", "service": "unlock" if ctx.state(eid) == "locked" else "lock", "target": {"entity_id": eid}}
    if dom == "media_player":
        return {"domain": "media_player", "service": "media_play_pause", "target": {"entity_id": eid}}
    if dom == "vacuum":
        svc = "return_to_base" if ctx.state(eid) == "cleaning" else "start"
        return {"domain": "vacuum", "service": svc, "target": {"entity_id": eid}}
    return None


def resolve_tap(ctx, cfg, eid, key="tap_action", default="more-info"):
    """Turn a Lovelace tap_action into ('post', action_id, confirm) / ('link', href) / None."""
    ta = cfg.get(key) or {"action": default}
    kind = ta.get("action", default)
    confirm = ""
    if ta.get("confirmation"):
        c = ta["confirmation"]
        confirm = c.get("text") if isinstance(c, dict) and c.get("text") else "Are you sure?"
    if kind in ("more-info", "toggle"):
        target = ta.get("entity") or eid
        if not target:
            return None
        act = entity_toggle_action(ctx, target)
        return ("post", ctx.action(act), confirm) if act else None
    if kind in ("perform-action", "call-service"):
        svc = ta.get("perform_action") or ta.get("service") or ""
        if "." not in svc:
            return None
        dom, name = svc.split(".", 1)
        act = {"domain": dom, "service": name, "data": ta.get("data") or ta.get("service_data") or {},
               "target": ta.get("target") or {}}
        return ("post", ctx.action(act), confirm)
    if kind == "navigate":
        return ("link", nav_href(ctx, ta.get("navigation_path", "")))
    if kind == "url" and ta.get("url_path"):
        return ("link", ta["url_path"])
    return None


def nav_href(ctx, path):
    path = path or ""
    m = re.match(r"^/([^/?#]+)/?([^/?#]*)", path)
    if m and m.group(1) in ctx.d.allowed_dashboards:
        dash, view = m.group(1), m.group(2)
        return "/?d=%s%s" % (dash, ("&v=" + view) if view else "")
    return "#"


def wrap_tap(ctx, tap, inner, cls, style=""):
    """Wrap clickable content in a form button or a link."""
    st = (' style="%s"' % style) if style else ""
    if not tap:
        return '<div class="%s"%s>%s</div>' % (cls, st, inner)
    # Old WebKit (iOS 9-10, Android 4.4) can't lay out a <button> as a flex box,
    # so the styled element is a span inside a plain button or link.
    body = '<span class="%s"%s>%s</span>' % (cls, st, inner)
    if tap[0] == "link":
        return '<a class="tap" href="%s">%s</a>' % (E(tap[1]), body)
    conf = (' data-confirm="%s"' % E(tap[2])) if tap[2] else ""
    # Volume buttons take the next tap while the last one is still on its way.
    many = " many" if (ctx.actions.get(tap[1]) or {}).get("volume_delta") else ""
    return ('<form method="post" action="/do" class="f%s"%s><input type="hidden" name="a" value="%s">'
            '<button type="submit" class="tap">%s</button></form>') % (many, conf, tap[1], body)


def post_button(ctx, act, inner, cls, confirm=""):
    return wrap_tap(ctx, ("post", ctx.action(act), confirm), inner, cls)


# --------------------------------------------------------------------------
# Conditions


def check_conditions(ctx, conds, eid=None):
    """Whether all conditions hold. A condition without an entity is about eid, the card's own entity."""
    conds = [conds] if isinstance(conds, dict) else conds
    return all(check_condition(ctx, c, eid) for c in conds or [])


def other_state(ctx, value):
    """The state of the entity that a condition names instead of a fixed value, or None."""
    if isinstance(value, str) and re.match(r"^\w+\.\w+$", value) and ctx.d.states.get(value):
        return ctx.state(value)
    return None


def as_number(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if not math.isnan(v) else None


def check_condition(ctx, c, own=None):
    """As in Home Assistant's validate-condition.ts."""
    ctype = c.get("condition") or "state"
    if ctype in ("and", "or", "not"):
        conds = c.get("conditions")
        if conds is None:
            return True
        if ctype == "and":
            return check_conditions(ctx, conds, own)
        met = any(check_condition(ctx, x, own) for x in ([conds] if isinstance(conds, dict) else conds))
        return met if ctype == "or" else not met
    if ctype not in ("state", "numeric_state"):
        return True  # screen, user, location, time: can't judge here, so show the card
    eid = c.get("entity_id") or c.get("entity") or own
    if isinstance(eid, list):
        return all(check_condition(ctx, dict(c, entity_id=e), own) for e in eid)
    st = ctx.st(eid)
    value = (st["attributes"].get(c["attribute"]) if c.get("attribute") else st["state"]) if st else None
    if ctype == "numeric_state":
        v = as_number(value)
        if v is None:
            return False
        above, below = (as_number(other_state(ctx, c.get(k)) or c.get(k)) for k in ("above", "below"))
        return (above is None or v > above) and (below is None or v < below)
    want = c.get("state") if c.get("state") is not None else c.get("state_not")
    if want is None:
        return False
    want = want if isinstance(want, list) else [want]
    names = [str(w) for w in want] + [s for s in (other_state(ctx, w) for w in want) if s is not None]
    return (("unknown" if value is None else str(value)) in names) == (c.get("state") is not None)


# --------------------------------------------------------------------------
# Cards


# Coloured circles and squares from 2019 (Unicode 12). iOS 12 and older Android
# show a striped or empty box for them. The older 🔴 🔵 ⚫ ⚪ are fine.
NEW_SHAPES = {
    "\U0001F7E0": "#f4900c", "\U0001F7E1": "#fdcb35", "\U0001F7E2": "#6cb544", "\U0001F7E3": "#a77bd8", "\U0001F7E4": "#a5673f",
    "\U0001F7E5": "#dd2e44", "\U0001F7E6": "#3b88e0", "\U0001F7E7": "#f4900c", "\U0001F7E8": "#fdcb35", "\U0001F7E9": "#6cb544",
    "\U0001F7EA": "#a77bd8", "\U0001F7EB": "#a5673f",
}
SHAPES_RE = re.compile("[\U0001F7E0-\U0001F7EB]")
# Whole SVGs and tags with their attributes stay as they are; only text gets the shapes.
SHAPES_IN_HTML_RE = re.compile(
    "<svg\\b.*?</svg>|<(?:[^<>\"']|\"[^\"]*\"|'[^']*')*>|([\U0001F7E0-\U0001F7EB])\ufe0f?", re.S)


def draw_shapes(out):
    """Draw the newer coloured circles and squares in some HTML, for browsers without these emoji."""
    if not SHAPES_RE.search(out):
        return out

    def shape(m):
        c = m.group(1)
        if not c:
            return m.group(0)
        return '<span class="shape%s" style="background-color:%s" role="img" aria-label="%s"></span>' % (
            " round" if c <= "\U0001F7E4" else "", NEW_SHAPES[c], c)
    return SHAPES_IN_HTML_RE.sub(shape, out)


def card_html(ctx, cfg):
    """Render one card to HTML ('' when it should not show)."""
    if not isinstance(cfg, dict):
        return ""
    t = cfg.get("type", "")
    mq = ""
    try:
        if cfg.get("visibility") and not check_conditions(ctx, cfg["visibility"], cfg.get("entity")):
            return ""
        mq = screen_query(cfg.get("visibility"))
        out = CARDS.get(t, fallback_card)(ctx, cfg)
    except Exception as e:  # one broken card must not break the page
        out = '<div class="card note">%s: %s</div>' % (E(t), E(e))
    if mq and out:
        out = '<div class="mq" data-mq="%s">%s</div>' % (E(mq), out)
    return out


def screen_query(conds):
    """Screen conditions can't be judged on the server: the tablet checks them with matchMedia."""
    qs = [c.get("media_query") for c in conds or [] if isinstance(c, dict) and c.get("condition") == "screen"
          and c.get("media_query") and "," not in c.get("media_query")]
    return " and ".join(qs)


def card_title(cfg):
    t = cfg.get("title")
    return '<div class="ctitle">%s</div>' % E(t) if t else ""


def tile_card(ctx, cfg):
    eid = cfg.get("entity")
    on = ctx.is_on(eid)
    dom = (eid or ".").split(".")[0]
    state = "" if cfg.get("hide_state") else '<span class="sec">%s</span>' % tile_state(ctx, eid, cfg.get("state_content"))
    # Like HA, a tile's colour shows while the entity is active; sensors always are.
    rgb = color_rgb(cfg.get("color"))
    active = ctx.state(eid) not in ("unavailable", "unknown") and (
        on or dom not in TOGGLE_DOMAINS | {"binary_sensor", "lock", "media_player", "climate", "vacuum"})
    ibox_style = card_style = ""
    if rgb and active:
        r, g, b = rgb
        ibox_style = ' style="color:rgb(%d,%d,%d);background:rgba(%d,%d,%d,.2)"' % (r, g, b, r, g, b)
        card_style = "border-color:rgba(%d,%d,%d,.75);background:rgba(%d,%d,%d,.12)" % (r, g, b, r, g, b)
    icon = '<span class="ibox"%s>%s</span>' % (ibox_style, ctx.icon(eid, cfg.get("icon")))
    text = '<span class="txt"><span class="nm">%s</span>%s</span>' % (E(ctx.name(eid, cfg.get("name"))), state)
    cls = "card tile d-%s%s%s%s" % (dom, " on" if on else "", " vert" if cfg.get("vertical") else "",
                                    " colored" if card_style else "")
    feats = tile_features(ctx, cfg, eid)
    if feats:
        # Controls under the tile; the top row only keeps the light split.
        st = (' style="%s"' % card_style) if card_style else ""
        if dom in PANEL_DOMAINS:
            itap = resolve_tap(ctx, cfg, eid, "icon_tap_action", "toggle")
            row = (wrap_tap(ctx, itap, icon, "ticon") if itap else icon) + \
                '<a class="tbody" href="%s">%s</a>' % (E(ctx.more_href(eid)), text)
        else:
            row = icon + text
            tap = resolve_tap(ctx, cfg, eid) if dom == "sensor" else None
            if tap:
                return '<div class="%s has-feat"%s>%s%s</div>' % (cls, st, wrap_tap(ctx, tap, row, "trow"), feats)
        return '<div class="%s has-feat"%s><div class="trow">%s</div>%s</div>' % (cls, st, row, feats)
    if dom in PANEL_DOMAINS and (cfg.get("tap_action") or {}).get("action", "more-info") == "more-info":
        # Like HA: the icon toggles, the rest opens the light's panel.
        itap = resolve_tap(ctx, cfg, eid, "icon_tap_action", "toggle")
        icon_html = wrap_tap(ctx, itap, icon, "ticon") if itap else icon
        body = '<a class="tbody" href="%s">%s</a>' % (E(ctx.more_href(eid)), text)
        st = (' style="%s"' % card_style) if card_style else ""
        return '<div class="%s split"%s>%s%s</div>' % (cls, st, icon_html, body)
    inner = icon + text
    tap = resolve_tap(ctx, cfg, eid)
    if tap is None and (dom in TOGGLE_DOMAINS or dom in RUN_DOMAINS):
        tap = resolve_tap(ctx, cfg, eid, "icon_tap_action", "toggle")
    return wrap_tap(ctx, tap, inner, cls, card_style)


MP_PAUSE, MP_PREVIOUS, MP_NEXT, MP_PLAY = 1, 16, 32, 16384


def tile_state(ctx, eid, content):
    """The tile's second line; state_content picks state, times and attributes."""
    if not content:
        return ctx.state_html(eid)
    items = content if isinstance(content, list) else [content]
    st = ctx.st(eid) or {}
    out = []
    for it in items:
        if it == "state":
            out.append(ctx.state_html(eid))
        elif it in ("last_changed", "last-changed", "last_updated", "last-updated"):
            d = parse_dt(st.get("lc" if "changed" in it else "lu"))
            if d:
                out.append(ctx.rel_html(d))
        else:
            v = (st.get("attributes") or {}).get(it)
            if v is not None and not isinstance(v, (list, dict)):
                key = "component.%s.entity_component._.state_attributes.%s.state.%s" % (eid.split(".")[0], it, v)
                out.append(E(ctx.tr(key) or str(v)))
    return " · ".join(out) or ctx.state_html(eid)


def trend_graph(ctx, eid, hours, rgb):
    """The trend-graph feature: a small line of the sensor's history."""
    a = ctx.attrs(eid)
    if not eid.startswith("sensor.") or not (a.get("unit_of_measurement") or a.get("state_class")):
        return ""
    hours = float(hours or 24)
    now = ctx.now.timestamp()
    t0 = now - hours * 3600
    # The last value in each of 120 steps: enough for a tile, light for an old tablet.
    steps = {}
    for t, v in history_series(ctx, [eid], hours)[0][1]:
        if isinstance(v, float):
            steps[int((max(t, t0) - t0) / (now - t0) * 120)] = (t, v)
    pts = [steps[k] for k in sorted(steps)]
    if not pts:
        return ""
    if len(pts) == 1:
        pts.insert(0, (t0, pts[0][1]))
    col = "rgb(%d,%d,%d)" % tuple(rgb) if rgb else "#4dd0c4"
    return '<div class="tgraph">%s</div>' % charts.line_chart([(col, pts)], t0, now, fill=True, labels=False, height=42)


def tile_features(ctx, cfg, eid):
    """HA tile features that make sense without JavaScript, as rows of buttons."""
    if not eid or ctx.state(eid) == "unavailable":
        return ""
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    sf = int(a.get("supported_features") or 0)
    target = {"entity_id": eid}
    rows = []
    for f in cfg.get("features") or []:
        ftype = f.get("type") if isinstance(f, dict) else None
        if ftype == "trend-graph":
            rows.append(trend_graph(ctx, eid, f.get("hours_to_show"), color_rgb(cfg.get("color"))))
        elif ftype == "media-player-playback":
            btns = []
            if sf & MP_PREVIOUS:
                btns.append(post_button(ctx, {"domain": "media_player", "service": "media_previous_track", "target": target},
                                        ctx.icon(None, "mdi:skip-previous"), "fbtn"))
            if st == "playing" and sf & MP_PAUSE:
                btns.append(post_button(ctx, {"domain": "media_player", "service": "media_pause", "target": target},
                                        ctx.icon(None, "mdi:pause"), "fbtn"))
            elif sf & MP_PLAY:
                btns.append(post_button(ctx, {"domain": "media_player", "service": "media_play", "target": target},
                                        ctx.icon(None, "mdi:play"), "fbtn"))
            if sf & MP_NEXT:
                btns.append(post_button(ctx, {"domain": "media_player", "service": "media_next_track", "target": target},
                                        ctx.icon(None, "mdi:skip-next"), "fbtn"))
            if btns:
                rows.append('<div class="frow">%s</div>' % "".join(btns))
        elif ftype in ("media-player-volume-buttons", "media-player-volume-slider"):
            vol = a.get("volume_level")
            if vol is None:
                continue
            step = volume_step(f.get("step"))
            # The server adds the step to the volume at the moment of the tap,
            # so quick repeated taps keep adding up.
            down = {"domain": "media_player", "service": "volume_set", "volume_delta": -step, "target": target}
            up = {"domain": "media_player", "service": "volume_set", "volume_delta": step, "target": target}
            rows.append('<div class="frow">%s<span class="fval">%d%%</span>%s</div>' % (
                post_button(ctx, down, ctx.icon(None, "mdi:volume-minus"), "fbtn"),
                round(float(vol) * 100), post_button(ctx, up, ctx.icon(None, "mdi:volume-plus"), "fbtn")))
        else:
            row = more_features(ctx, f, eid, ftype, a, st, sf)
            if row:
                rows.append(row)
    return '<div class="tfeat">%s</div>' % "".join(rows) if rows else ""


def svc(domain, service, eid, **data):
    return {"domain": domain, "service": service, "data": data, "target": {"entity_id": eid}}


def btn_row(ctx, items):
    """Equal-width buttons: items = [(action, inner_html, selected)]."""
    return '<div class="frow">%s</div>' % "".join(
        post_button(ctx, act, inner, "fbtn" + (" sel" if sel else "")) for act, inner, sel in items)


def pill_row(ctx, items):
    """Wrapping pills for longer lists of options."""
    return '<div class="pills fpills">%s</div>' % "".join(
        post_button(ctx, act, inner, "pill" + (" sel" if sel else "")) for act, inner, sel in items)


def stepper(ctx, eid, domain, service, field, value_html, step, attr=None, lo=None, hi=None):
    def act(s):
        return {"domain": domain, "service": service, "target": {"entity_id": eid},
                "delta": {"field": field, "step": s, "attr": attr, "min": lo, "max": hi}}
    return '<div class="frow">%s<span class="fval">%s</span>%s</div>' % (
        post_button(ctx, act(-step), ctx.icon(None, "mdi:minus"), "fbtn"), value_html,
        post_button(ctx, act(step), ctx.icon(None, "mdi:plus"), "fbtn"))


def attr_label(ctx, eid, attr, value):
    dom = eid.split(".")[0]
    return ctx.tr("component.%s.entity_component._.state_attributes.%s.state.%s" % (dom, attr, value)) or humanize(value)


# (attribute with the list, attribute with the current value, service, field) per mode feature
MODE_FEATURES = {
    "climate-hvac-modes": ("climate", "hvac_modes", None, "set_hvac_mode", "hvac_mode"),
    "climate-preset-modes": ("climate", "preset_modes", "preset_mode", "set_preset_mode", "preset_mode"),
    "climate-fan-modes": ("climate", "fan_modes", "fan_mode", "set_fan_mode", "fan_mode"),
    "climate-swing-modes": ("climate", "swing_modes", "swing_mode", "set_swing_mode", "swing_mode"),
    "climate-swing-horizontal-modes": ("climate", "swing_horizontal_modes", "swing_horizontal_mode",
                                       "set_swing_horizontal_mode", "swing_horizontal_mode"),
    "fan-preset-modes": ("fan", "preset_modes", "preset_mode", "set_preset_mode", "preset_mode"),
    "humidifier-modes": ("humidifier", "available_modes", "mode", "set_mode", "mode"),
    "water-heater-operation-modes": ("water_heater", "operation_list", None, "set_operation_mode", "operation_mode"),
}
VACUUM_COMMANDS = {"stop": ("stop", "mdi:stop"), "clean_spot": ("clean_spot", "mdi:target-variant"),
                   "locate": ("locate", "mdi:map-marker"), "return_home": ("return_to_base", "mdi:home-import-outline")}
ALARM_SERVICES = {"armed_home": "alarm_arm_home", "armed_away": "alarm_arm_away", "armed_night": "alarm_arm_night",
                  "armed_vacation": "alarm_arm_vacation", "armed_custom_bypass": "alarm_arm_custom_bypass",
                  "disarmed": "alarm_disarm"}


def more_features(ctx, f, eid, ftype, a, st, sf):
    dom = eid.split(".")[0]
    if ftype == "toggle":
        on = ctx.is_on(eid)
        return btn_row(ctx, [(svc("homeassistant", "turn_off", eid), ctx.t("off"), not on),
                             (svc("homeassistant", "turn_on", eid), ctx.t("on"), on)])
    if ftype == "light-brightness" and dom == "light":
        cur = round(a["brightness"] / 2.55) if st == "on" and a.get("brightness") else None
        return btn_row(ctx, [(svc("light", "turn_on", eid, brightness_pct=p), "%d%%" % p, cur is not None and abs(cur - p) <= 3)
                             for p in BRIGHTNESS_STEPS])
    if ftype == "light-color-temp" and dom == "light" and "color_temp" in (a.get("supported_color_modes") or []):
        lo, hi = a.get("min_color_temp_kelvin") or 2000, a.get("max_color_temp_kelvin") or 6500
        cur = a.get("color_temp_kelvin") if st == "on" and a.get("color_mode") == "color_temp" else None
        items = []
        for k, _ in WHITE_PRESETS:
            k = max(lo, min(hi, k))
            items.append((svc("light", "turn_on", eid, color_temp_kelvin=k),
                          '<span class="fsw" style="background:rgb(%d,%d,%d)"></span>' % kelvin_rgb(k),
                          bool(cur and abs(cur - k) < 250)))
        return btn_row(ctx, items)
    if ftype == "select-options" and dom in ("select", "input_select"):
        opts = f.get("options") or a.get("options") or []
        return pill_row(ctx, [(svc(dom, "select_option", eid, option=o), E(ctx.tstate(eid, o)), o == st) for o in opts])
    if ftype == "numeric-input" and dom in ("number", "input_number"):
        step = float(a.get("step") or 1)
        return stepper(ctx, eid, dom, "set_value", "value", ctx.state_html(eid), step, None, a.get("min"), a.get("max"))
    if ftype == "target-temperature" and dom in ("climate", "water_heater") and a.get("temperature") is not None:
        step = float(a.get("target_temp_step") or (0.5 if dom == "climate" else 1))
        return stepper(ctx, eid, dom, "set_temperature", "temperature", "%s°" % E(str(a["temperature"])), step,
                       "temperature", a.get("min_temp"), a.get("max_temp"))
    if ftype in MODE_FEATURES and dom == MODE_FEATURES[ftype][0]:
        _, list_attr, cur_attr, service, field = MODE_FEATURES[ftype]
        cur = a.get(cur_attr) if cur_attr else st
        wanted = f.get(list_attr) or f.get("modes") or f.get("operation_modes")
        modes = [m for m in (a.get(list_attr) or []) if not wanted or m in wanted]
        lab = (lambda m: ctx.tstate(eid, m)) if cur_attr is None else (lambda m: attr_label(ctx, eid, cur_attr, m))
        return pill_row(ctx, [(svc(dom, service, eid, **{field: m}), E(lab(m)), m == cur) for m in modes])
    if ftype == "vacuum-commands" and dom == "vacuum":
        items = []
        for c in f.get("commands") or ["start_pause", "return_home"]:
            if c == "start_pause":
                if st == "cleaning":
                    items.append((svc("vacuum", "pause", eid), ctx.icon(None, "mdi:pause"), False))
                else:
                    items.append((svc("vacuum", "start", eid), ctx.icon(None, "mdi:play"), False))
            elif c in VACUUM_COMMANDS:
                service, icon = VACUUM_COMMANDS[c]
                items.append((svc("vacuum", service, eid), ctx.icon(None, icon), False))
        return btn_row(ctx, items) if items else ""
    if ftype == "lawn-mower-commands" and dom == "lawn_mower":
        items = []
        for c in f.get("commands") or ["start_pause", "dock"]:
            if c == "start_pause":
                items.append((svc("lawn_mower", "pause" if st == "mowing" else "start_mowing", eid),
                              ctx.icon(None, "mdi:pause" if st == "mowing" else "mdi:play"), False))
            elif c == "dock":
                items.append((svc("lawn_mower", "dock", eid), ctx.icon(None, "mdi:home-import-outline"), False))
        return btn_row(ctx, items)
    if ftype == "alarm-modes" and dom == "alarm_control_panel" and not a.get("code_arm_required"):
        modes = [m for m in f.get("modes") or ["armed_home", "armed_away"] if m in ALARM_SERVICES]
        return pill_row(ctx, [(svc("alarm_control_panel", ALARM_SERVICES[m], eid), E(ctx.tstate(eid, m)), m == st)
                              for m in modes])
    if ftype == "cover-open-close" and dom == "cover":
        items = []
        if sf & 1:
            items.append((svc("cover", "open_cover", eid), ctx.icon(None, "mdi:arrow-up"), False))
        if sf & 8:
            items.append((svc("cover", "stop_cover", eid), ctx.icon(None, "mdi:stop"), False))
        if sf & 2:
            items.append((svc("cover", "close_cover", eid), ctx.icon(None, "mdi:arrow-down"), False))
        return btn_row(ctx, items) if items else ""
    if ftype == "cover-position" and dom == "cover":
        cur = a.get("current_position")
        return btn_row(ctx, [(svc("cover", "set_cover_position", eid, position=p), "%d%%" % p, cur == p) for p in (0, 25, 50, 75, 100)])
    if ftype == "fan-speed" and dom == "fan":
        step = float(a.get("percentage_step") or 25)
        n = int(round(100 / step)) if step else 4
        stops = [int(round(i * 100.0 / n)) for i in range(0, n + 1)] if n <= 6 else [0, 25, 50, 75, 100]
        cur = a.get("percentage") if st == "on" else 0
        return btn_row(ctx, [(svc("fan", "set_percentage", eid, percentage=p), ctx.t("off") if p == 0 else "%d%%" % p, cur == p)
                             for p in stops])
    if ftype == "lock-commands" and dom == "lock":
        return btn_row(ctx, [(svc("lock", "lock", eid), ctx.icon(None, "mdi:lock"), st == "locked"),
                             (svc("lock", "unlock", eid), ctx.icon(None, "mdi:lock-open-variant"), st == "unlocked")])
    if ftype == "update-actions" and dom == "update" and st == "on":
        return btn_row(ctx, [(svc("update", "install", eid), ctx.t("install"), False)])
    if ftype == "counter-actions" and dom == "counter":
        names = {"decrement": "mdi:minus", "increment": "mdi:plus", "reset": "mdi:restore"}
        return btn_row(ctx, [(svc("counter", c, eid), ctx.icon(None, names[c]), False)
                             for c in f.get("actions") or ["decrement", "increment", "reset"] if c in names])
    return ""


def button_card(ctx, cfg):
    eid = cfg.get("entity")
    dom = (eid or ".").split(".")[0]
    default = "toggle" if dom in TOGGLE_DOMAINS or dom in RUN_DOMAINS else "more-info"
    tap = resolve_tap(ctx, cfg, eid, default=default)
    parts = []
    if cfg.get("show_icon", True):
        ic = ctx.icon(eid, cfg.get("icon"))
        ih = str(cfg.get("icon_height") or "")
        if re.match(r"^\d+(\.\d+)?(px|em|rem|%)$", ih):
            ic = ic.replace('class="ic"', 'class="ic" style="width:%s;height:%s"' % (ih, ih), 1)
        parts.append('<span class="bicon">%s</span>' % ic)
    if cfg.get("show_name", True):
        nm = ctx.name(eid, cfg.get("name")) or ""
        parts.append('<span class="nm">%s</span>' % E(nm))
    if cfg.get("show_state") and eid:
        parts.append('<span class="sec">%s</span>' % ctx.state_html(eid))
    on = eid and ctx.is_on(eid)
    return wrap_tap(ctx, tap, "".join(parts), "card button d-%s%s" % (dom, " on" if on else ""))


def entity_row(ctx, row, state_color=False):
    if isinstance(row, str):
        row = {"entity": row}
    rtype = row.get("type")
    if rtype == "divider":
        return '<div class="divider"></div>'
    if rtype == "section":
        return '<div class="rsection">%s</div>' % E(row.get("label", ""))
    if rtype == "weblink":
        return '<a class="row" href="%s"><span class="ricon">%s</span><span class="rname">%s</span></a>' % (
            E(row.get("url", "#")), ctx.icon(None, row.get("icon") or "mdi:link"), E(row.get("name", row.get("url", ""))))
    if rtype == "conditional":
        if check_conditions(ctx, row.get("conditions")):
            return entity_row(ctx, row.get("row") or {}, state_color)
        return ""
    if rtype == "buttons":
        items = []
        for b in row.get("entities") or []:
            b = {"entity": b} if isinstance(b, str) else dict(b)
            b.setdefault("show_name", True)
            b.setdefault("show_state", False)
            b.setdefault("tap_action", {"action": "toggle"})
            items.append(badge(ctx, b))
        return '<div class="row chips">%s</div>' % "".join(items)
    if rtype in ("button", "call-service") or (rtype is None and "entity" not in row):
        tap = resolve_tap(ctx, row, row.get("entity"), default="toggle")
        inner = '<span class="ricon">%s</span><span class="rname">%s</span><span class="rstate">%s</span>' % (
            ctx.icon(row.get("entity"), row.get("icon")), E(ctx.name(row.get("entity"), row.get("name"))),
            E(row.get("action_name") or ctx.t("run")))
        return wrap_tap(ctx, tap, inner, "row")
    eid = row.get("entity")
    dom = (eid or ".").split(".")[0]
    on = ctx.is_on(eid)
    sec = ""
    si = row.get("secondary_info")
    if si == "last-changed" and ctx.st(eid):
        d = parse_dt(ctx.st(eid).get("lc"))
        sec = '<span class="rsec">%s</span>' % ctx.rel_html(d) if d else ""
    elif si == "last-updated" and ctx.st(eid):
        d = parse_dt(ctx.st(eid).get("lu"))
        sec = '<span class="rsec">%s</span>' % ctx.rel_html(d) if d else ""
    elif si == "entity-id":
        sec = '<span class="rsec">%s</span>' % E(eid)
    name = '<span class="rname">%s%s</span>' % (E(ctx.name(eid, row.get("name"))), sec)
    icon_cls = "ricon" + (" on" if on and (state_color or dom in TOGGLE_DOMAINS) else "")
    icon = '<span class="%s">%s</span>' % (icon_cls, ctx.icon(eid, row.get("icon")))
    if dom in TOGGLE_DOMAINS and ctx.state(eid) not in ("unavailable", "unknown") and not row.get("attribute"):
        tap = resolve_tap(ctx, row, eid, default="toggle")
        sw = '<span class="sw%s"><span class="knob"></span></span>' % (" on" if on else "")
        return wrap_tap(ctx, tap, icon + name + sw, "row d-" + dom)
    if dom in RUN_DOMAINS:
        tap = resolve_tap(ctx, row, eid, default="toggle")
        label = row.get("action_name") or ctx.t(RUN_DOMAINS[dom][1])
        return wrap_tap(ctx, tap, icon + name + '<span class="rbtn">%s</span>' % E(label), "row d-" + dom)
    val = ctx.state_html(eid, row.get("attribute"))
    if row.get("attribute") and row.get("suffix"):
        val += " " + E(row["suffix"])
    tap = resolve_tap(ctx, row, eid, default="none") if row.get("tap_action") else None
    return wrap_tap(ctx, tap, icon + name + '<span class="rstate">%s</span>' % val, "row")


def entities_card(ctx, cfg):
    rows = "".join(entity_row(ctx, r, cfg.get("state_color", False)) for r in cfg.get("entities") or [])
    title = cfg.get("title")
    head = ""
    if title:
        head = '<div class="ctitle">%s%s</div>' % (ctx.icon(None, cfg["icon"]) if cfg.get("icon") else "", E(title))
    return '<div class="card entities">%s%s</div>' % (head, rows)


def glance_card(ctx, cfg):
    items = []
    for e in cfg.get("entities") or []:
        if isinstance(e, str):
            e = {"entity": e}
        eid = e.get("entity")
        parts = []
        if cfg.get("show_name", True):
            parts.append('<span class="gname">%s</span>' % E(ctx.name(eid, e.get("name"))))
        if cfg.get("show_icon", True):
            parts.append('<span class="gicon%s">%s</span>' % (" on" if ctx.is_on(eid) and cfg.get("state_color", True) else "", ctx.icon(eid, e.get("icon"))))
        if cfg.get("show_state", True) and e.get("show_state", True):
            parts.append('<span class="gstate">%s</span>' % ctx.state_html(eid))
        tap = resolve_tap(ctx, e, eid, default="none") if e.get("tap_action") or cfg.get("tap_action") else None
        items.append(wrap_tap(ctx, tap, "".join(parts), "gitem"))
    try:
        cols = int(cfg.get("columns") or min(5, max(1, len(items))))
    except (TypeError, ValueError):
        cols = 5
    width = 100.0 / max(1, cols)
    cells = "".join('<div class="gcell" style="width:%.4f%%">%s</div>' % (width, i) for i in items)
    return '<div class="card glance">%s<div class="gwrap">%s</div></div>' % (card_title(cfg), cells)


def sensor_card(ctx, cfg):
    eid = cfg.get("entity")
    graph = ""
    if cfg.get("graph") in ("line", "bar"):
        hours = float(cfg.get("hours_to_show") or 24)
        series = history_series(ctx, [eid], hours)
        # The history also has states like "unavailable": the line skips them, as in HA.
        pts = [(t, v) for t, v in series[0][1] if isinstance(v, float)]
        if pts:
            now = ctx.now.timestamp()
            graph = charts.line_chart([("#4dd0c4", pts)], now - hours * 3600, now, fill=True, labels=False,
                                      height=60)
    return ('<div class="card sensor%s"><div class="shead"><span class="sname">%s</span>%s</div>'
            '<div class="sval">%s</div>%s</div>') % (" has-graph" if graph else "", E(ctx.name(eid, cfg.get("name"))),
                                                     ctx.icon(eid, cfg.get("icon")), ctx.value_html(eid), graph)


def entity_card(ctx, cfg):
    eid = cfg.get("entity")
    val = ctx.value_html(eid, cfg.get("attribute"))
    if cfg.get("unit"):
        val += "<small> %s</small>" % E(cfg["unit"])
    inner = ('<div class="shead"><span class="sname">%s</span>%s</div><div class="sval">%s</div>'
             % (E(ctx.name(eid, cfg.get("name"))), ctx.icon(eid, cfg.get("icon")), val))
    tap = resolve_tap(ctx, cfg, eid, default="none") if cfg.get("tap_action") else None
    return wrap_tap(ctx, tap, inner, "card sensor")


def badge(ctx, b):
    if isinstance(b, str):
        b = {"entity": b}
    eid = b.get("entity")
    if b.get("visibility") and not check_conditions(ctx, b["visibility"], eid):
        return ""
    parts = []
    if b.get("show_icon", True):
        parts.append(ctx.icon(eid, b.get("icon")))
    if b.get("show_name"):
        parts.append('<span class="bn">%s</span>' % E(ctx.name(eid, b.get("name"))))
    if b.get("show_state", True) and eid:
        parts.append('<span class="bs">%s</span>' % ctx.state_html(eid))
    tap = resolve_tap(ctx, b, eid, default="none") if b.get("tap_action") else None
    return wrap_tap(ctx, tap, "".join(parts), "chip" + (" on" if eid and ctx.is_on(eid) else ""))


def heading_card(ctx, cfg):
    style = cfg.get("heading_style", "title")
    icon = ctx.icon(None, cfg["icon"]) if cfg.get("icon") else ""
    badges = "".join(badge(ctx, b) for b in (cfg.get("badges") or cfg.get("entities") or []))
    tap = resolve_tap(ctx, cfg, None, default="none") if cfg.get("tap_action") else None
    head = wrap_tap(ctx, tap, icon + '<span>%s</span>' % E(cfg.get("heading", "")), "htext")
    return '<div class="card heading %s">%s<div class="hbadges">%s</div></div>' % (E(style), head, badges)


def markdown_card(ctx, cfg):
    content = str(cfg.get("content") or "")
    if "{{" in content or "{%" in content:
        rendered = ctx.d.templates.get(content)
        if rendered is None:
            ctx.need(("template", content))
            rendered = ""
    else:
        rendered = content
    if cfg.get("show_empty") is False and not (rendered or "").strip():
        return ""
    body = re.sub(r'(<img[^>]*\ssrc=")(/[^"]*)"', lambda m: '%s%s"' % (m.group(1), E(ctx.image(html.unescape(m.group(2))))),
                  ctx.d.markdown(rendered))
    return '<div class="card markdown%s">%s<div class="md">%s</div></div>' % (
        " plain" if cfg.get("text_only") else "", card_title(cfg), body)


def clock_card(ctx, cfg):
    secs = "1" if cfg.get("show_seconds") else "0"
    size = cfg.get("clock_size", "small")
    now = ctx.local(ctx.now)
    date = "%s %d %s" % (ctx.days()[now.weekday()], now.day, ctx.months()[now.month - 1])
    if cfg.get("clock_style") == "analog":
        h = (now.hour % 12 + now.minute / 60.0) * 30
        m = now.minute * 6
        ticks = "".join('<line x1="50" y1="6" x2="50" y2="%d" transform="rotate(%d 50 50)"/>' % (12 if i % 3 == 0 else 9, i * 30)
                        for i in range(12))
        sec_hand = ('<line class="ahs" x1="50" y1="58" x2="50" y2="12" transform="rotate(%d 50 50)"/>' % (now.second * 6)
                    if secs == "1" else "")
        face = ('<svg class="aclock" viewBox="0 0 100 100" data-analog="%s"><circle cx="50" cy="50" r="47"/>'
                '<g class="ticks">%s</g><line class="ahh" x1="50" y1="54" x2="50" y2="28" transform="rotate(%.1f 50 50)"/>'
                '<line class="ahm" x1="50" y1="56" x2="50" y2="16" transform="rotate(%d 50 50)"/>%s'
                '<circle cx="50" cy="50" r="2.5" class="ahc"/></svg>') % (secs, ticks, h, m, sec_hand)
        return '<div class="card clock analog size-%s">%s%s<div class="date" data-date="1">%s</div></div>' % (
            E(size), card_title(cfg), face, date)
    t = now.strftime("%H:%M:%S" if secs == "1" else "%H:%M")
    return ('<div class="card clock size-%s%s">%s<div class="time" data-clock="%s">%s</div>'
            '<div class="date" data-date="1">%s</div></div>') % (
        E(size), " secs" if secs == "1" else "", card_title(cfg), secs, t, date)


def weather_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    parts = []
    if cfg.get("show_current", True):
        unit = a.get("temperature_unit", "")
        extra = []
        if a.get("humidity") is not None:
            extra.append("%s%% humidity" % a["humidity"])
        if a.get("wind_speed") is not None:
            extra.append("%s %s wind" % (a["wind_speed"], a.get("wind_speed_unit", "")))
        parts.append(('<div class="wnow"><span class="wicon">%s</span><span class="wtemp">%s<small>%s</small></span>'
                      '<span class="wcond"><b>%s</b><br>%s</span></div>') % (
            ctx.icon(eid, None, st), E("–" if a.get("temperature") is None else a["temperature"]), E(unit),
            E(ctx.name(eid, cfg["name"]) if cfg.get("name") else ctx.tstate(eid)), E(" · ".join(extra))))
    if cfg.get("show_forecast", True):
        ftype = cfg.get("forecast_type", "daily")
        fc = ctx.d.forecasts.get((eid, ftype))
        if fc is None:
            ctx.need(("forecast", eid, ftype))
            fc = []
        items = []
        for f in fc[: int(cfg.get("forecast_slots", 5))]:
            d = parse_dt(f.get("datetime"))
            if not d:
                continue
            d = ctx.local(d)
            label = d.strftime("%H:%M") if ftype == "hourly" else ctx.days()[d.weekday()]
            lo = f.get("templow")
            items.append(('<div class="fday"><span class="fl">%s</span>%s<span class="fhi">%s°</span>'
                          '<span class="flo">%s</span></div>') % (
                label, ctx.icon(None, "mdi:" + WEATHER_ICONS.get(f.get("condition"), "weather-cloudy")),
                E(round(f["temperature"]) if f.get("temperature") is not None else "–"), (E(str(round(lo))) + "°") if lo is not None else "&nbsp;"))
        parts.append('<div class="fc">%s</div>' % "".join(items))
    return '<div class="card weather">%s</div>' % "".join(parts)


def light_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    on = ctx.is_on(eid)
    pct = "%d%%" % round(a["brightness"] / 2.55) if on and a.get("brightness") else ctx.tstate(eid)
    inner = '<span class="lbig">%s</span><span class="lpct">%s</span><span class="nm">%s</span>' % (
        ctx.icon(eid, cfg.get("icon")), E(pct), E(ctx.name(eid, cfg.get("name"))))
    return wrap_tap(ctx, resolve_tap(ctx, cfg, eid, default="toggle"), inner, "card light" + (" on" if on else ""))


def thermostat_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    target = a.get("temperature")
    step = float(a.get("target_temp_step") or 0.5)
    btns = ""
    if target is not None:
        # The server adds the step at the moment of the tap, so quick taps add up.
        def change(by):
            return {"domain": "climate", "service": "set_temperature", "target": {"entity_id": eid},
                    "delta": {"field": "temperature", "step": by, "attr": "temperature",
                              "min": a.get("min_temp"), "max": a.get("max_temp")}}
        btns = '<div class="tbtns">%s<span class="ttarget">%s°</span>%s</div>' % (
            post_button(ctx, change(-step), "−", "tbtn"),
            E(str(target)), post_button(ctx, change(step), "+", "tbtn"))
    return ('<div class="card thermo"><div class="ctitle">%s</div><div class="sval">%s°</div>'
            '<div class="sec">%s</div>%s</div>') % (E(ctx.name(eid, cfg.get("name"))),
                                                    E("–" if a.get("current_temperature") is None else a["current_temperature"]), E(ctx.tstate(eid)), btns)


def gauge_color(value):
    """A gauge colour as in HA, in a form that old browsers can draw.

    SVG draws nothing for a colour it doesn't know, so names from HA's theme
    are resolved here, and anything unknown becomes HA's default blue."""
    rgb = color_rgb(value)
    if rgb:
        return "#%02x%02x%02x" % rgb
    if isinstance(value, str) and value.strip().lower() in CSS_COLORS:
        return value.strip().lower()
    return GAUGE_COLORS["normal"]


def gauge_card(ctx, cfg):
    eid = cfg.get("entity")
    lo, hi = (float(d if cfg.get(k) is None else cfg[k]) for k, d in (("min", 0), ("max", 100)))
    try:
        v = float(ctx.attrs(eid).get(cfg["attribute"]) if cfg.get("attribute") else ctx.state(eid))
        if not math.isfinite(v):
            raise ValueError("no value")
        pct = max(0.0, min(1.0, (v - lo) / (hi - lo)))
    except (TypeError, ValueError, ZeroDivisionError):
        v, pct = None, None
    # Like HA: the colour of the highest threshold at or below the value.
    steps = []
    for seg in cfg.get("segments") or []:
        if isinstance(seg, dict) and seg.get("from") is not None:
            steps.append((float(seg["from"]), gauge_color(seg.get("color"))))
    sev = cfg.get("severity") or {}
    if not steps and sev:
        steps = [(float(sev[n]), GAUGE_COLORS[n]) for n in ("green", "yellow", "red") if sev.get(n) is not None]
    steps.sort(key=lambda s: s[0])
    col = GAUGE_COLORS["normal"] if steps else gauge_color(cfg.get("color"))
    if v is not None:
        for f, c in steps:
            if v >= f:
                col = c
    segs = [((f - lo) / (hi - lo), c) for f, c in steps or [(lo, col)]] if hi != lo else None
    value = ctx.value_html(eid) if not cfg.get("attribute") else E(str(v if v is not None else "–"))
    if cfg.get("unit") and v is not None:
        value = E(charts.fmt_num(v)) + "<small> %s</small>" % E(cfg["unit"])
    return ('<div class="card gauge">%s<div class="gval">%s</div><div class="gname">%s</div></div>') % (
        charts.gauge(pct, col, segs, bool(cfg.get("needle"))), value, E(ctx.name(eid, cfg.get("name"))))


GAUGE_COLORS = {"green": "#43a047", "yellow": "#f9a825", "red": "#e53935", "normal": "#039be5"}
# CSS colour names that HA's theme doesn't define itself.
CSS_COLORS = set("""
aliceblue antiquewhite aqua aquamarine azure beige bisque blanchedalmond blueviolet burlywood cadetblue chartreuse
chocolate coral cornflowerblue cornsilk crimson darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki
darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray
darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue firebrick floralwhite
forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray greenyellow honeydew hotpink indianred ivory khaki
lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen
lightgrey lightpink lightsalmon lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow
limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen mediumslateblue
mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream mistyrose moccasin navajowhite navy oldlace
olive olivedrab orangered orchid palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru plum
powderblue rebeccapurple rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue
slateblue slategray slategrey snow springgreen steelblue tan thistle tomato turquoise violet wheat whitesmoke
yellowgreen""".split())


def alarm_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    btns = ""
    if not a.get("code_arm_required") and not a.get("code_format"):
        acts = ["disarm"] if st.startswith("armed") or st in ("triggered", "arming", "pending") else \
            ["arm_" + s.replace("arm_", "") for s in (cfg.get("states") or ["arm_home", "arm_away"])]
        btns = "".join(post_button(ctx, {"domain": "alarm_control_panel", "service": "alarm_" + s,
                                         "target": {"entity_id": eid}}, E(humanize(s)), "pill") for s in acts)
    return ('<div class="card alarm"><div class="ahead">%s<span><b>%s</b><br>%s</span></div><div class="pills">%s</div></div>'
            % (ctx.icon(eid, None, st), E(ctx.name(eid, cfg.get("name"))), E(ctx.tstate(eid)), btns))


def todo_card(ctx, cfg):
    eid = cfg.get("entity") or "todo.shopping_list"
    items = ctx.d.todos.get(eid)
    ctx.st(eid)  # refresh when the count changes
    if items is None:
        ctx.need(("todo", eid))
        items = []
    open_items = [i for i in items if i.get("status") == "needs_action"]
    done = [i for i in items if i.get("status") == "completed"]
    rows = []
    for i in open_items:
        act = {"domain": "todo", "service": "update_item", "data": {"item": i["uid"], "status": "completed"},
               "target": {"entity_id": eid}}
        due = ""
        if i.get("due"):
            due = '<span class="rsec">%s</span>' % E(str(i["due"])[:16].replace("T", " "))
        rows.append(post_button(ctx, act, '<span class="cbox"></span><span class="rname">%s%s</span>' % (E(i.get("summary", "")), due), "row todo"))
    if not open_items:
        rows.append('<div class="row empty">%s</div>' % E(ctx.t("empty_todo")))
    foot = ""
    if done and not cfg.get("hide_completed"):
        foot = post_button(ctx, {"domain": "todo", "service": "remove_completed_items", "target": {"entity_id": eid}},
                           E(ctx.t("clear_done", len(done))), "pill")
    add = ""
    if not cfg.get("hide_create"):
        aid = ctx.action({"domain": "todo", "service": "add_item", "form_field": "item", "target": {"entity_id": eid}})
        add = ('<form method="post" action="/do" class="f addform"><input type="hidden" name="a" value="%s">'
               '<input type="text" name="item" placeholder="%s" autocomplete="off" autocorrect="off">'
               '<button type="submit" class="addbtn">%s</button></form>') % (aid, E(ctx.t("add_item")), ctx.icon(None, "mdi:plus"))
    return '<div class="card todo-card">%s%s%s<div class="tfoot">%s</div></div>' % (
        card_title(cfg), add, "".join(rows), foot)


def media_card(ctx, cfg):
    eid = cfg.get("entity")
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    sf = int(a.get("supported_features") or 0)
    title = a.get("media_title") or ""
    artist = a.get("media_artist") or a.get("media_album_name") or ""
    art = ""
    if a.get("entity_picture") and st in ("playing", "paused"):
        art = '<img class="mart" src="%s" alt="">' % E(ctx.image(a["entity_picture"]))
    target = {"entity_id": eid}
    btns = []
    if st not in ("off", "unavailable", "unknown"):
        if sf & MP_PREVIOUS:
            btns.append(post_button(ctx, {"domain": "media_player", "service": "media_previous_track", "target": target},
                                    ctx.icon(None, "mdi:skip-previous"), "roundbtn small"))
        btns.append(post_button(ctx, {"domain": "media_player", "service": "media_play_pause", "target": target},
                                ctx.icon(None, "mdi:pause" if st == "playing" else "mdi:play"), "roundbtn"))
        if sf & MP_NEXT:
            btns.append(post_button(ctx, {"domain": "media_player", "service": "media_next_track", "target": target},
                                    ctx.icon(None, "mdi:skip-next"), "roundbtn small"))
    text = '<div class="mtext"><b>%s</b><br>%s</div>' % (
        E(title or ctx.name(eid, cfg.get("name"))),
        E(artist if title else ctx.tstate(eid)) + (('<br><span class="msrc">%s</span>' % E(ctx.name(eid, cfg.get("name")))) if title else ""))
    return '<div class="card media%s">%s<div class="mrow">%s<div class="mbtns2">%s</div></div></div>' % (
        " has-art" if art else "", art, text, "".join(btns))


def camera_img(ctx, cam, extra=""):
    """A camera still through the app's own token, reloaded every 10 s like HA's 'auto' view."""
    src = ctx.image("/api/camera_proxy/%s?width=640" % cam)
    return '<img src="%s" data-src="%s" data-refresh="10" alt=""%s>' % (E(src), E(src), extra)


def entity_img(ctx, eid, image=None):
    if not image and eid and eid.startswith("camera.") and ctx.state(eid) != "unavailable":
        return camera_img(ctx, eid)
    img = image or ctx.attrs(eid).get("entity_picture") or ""
    return '<img src="%s" alt="">' % E(ctx.image(img))


def picture_card(ctx, cfg):
    src = ctx.image(ctx.attrs(cfg["image_entity"]).get("entity_picture") if cfg.get("image_entity") else cfg.get("image"))
    tap = resolve_tap(ctx, cfg, None, default="none") if cfg.get("tap_action") else None
    return wrap_tap(ctx, tap, '<img src="%s" alt="">' % E(src), "card picture")


def picture_entity_card(ctx, cfg):
    eid = cfg.get("entity")
    pic = entity_img(ctx, eid, cfg.get("image"))
    cap = ""
    if cfg.get("show_name", True) or cfg.get("show_state", True):
        cap = '<span class="pcap">%s%s</span>' % (
            E(ctx.name(eid, cfg.get("name"))) if cfg.get("show_name", True) else "",
            (" · " + ctx.state_html(eid)) if cfg.get("show_state", True) else "")
    tap = resolve_tap(ctx, cfg, eid, default="none") if cfg.get("tap_action") else None
    return wrap_tap(ctx, tap, pic + cap, "card picture")


def picture_glance_card(ctx, cfg):
    if cfg.get("image"):
        pic = '<img src="%s" alt="">' % E(ctx.image(cfg["image"]))
    else:
        pic = entity_img(ctx, cfg.get("camera_image") or cfg.get("entity"))
    chips = "".join(badge(ctx, dict(e, show_state=bool(e.get("show_state"))) if isinstance(e, dict) else {"entity": e, "show_state": False,
                                                                                       "tap_action": {"action": "toggle"}})
                    for e in cfg.get("entities") or [])
    return '<div class="card picture">%s<span class="pcap">%s <span class="pchips">%s</span></span></div>' % (
        pic, E(cfg.get("title", "")), chips)


def stack_card(ctx, cfg, cls):
    inner = "".join('<div class="si">%s</div>' % h for h in (card_html(ctx, c) for c in cfg.get("cards") or []) if h)
    return '<div class="stack %s">%s%s</div>' % (cls, card_title(cfg), inner)


def grid_card(ctx, cfg):
    cols = int(cfg.get("columns", 3) or 3)
    width = 100.0 / cols
    inner = "".join('<div class="gi" style="width:%.4f%%">%s</div>' % (width, h)
                    for h in (card_html(ctx, c) for c in cfg.get("cards") or []) if h)
    return '<div class="stack grid">%s<div class="gwrap2">%s</div></div>' % (card_title(cfg), inner)


def conditional_card(ctx, cfg):
    if check_conditions(ctx, cfg.get("conditions")):
        return card_html(ctx, cfg.get("card") or {})
    return ""


def state_filter(st, f):
    """One state_filter of an entity-filter card, as in Home Assistant's evaluate-filter.ts."""
    f = f if isinstance(f, dict) else {"value": f}
    op, want = f.get("operator") or "==", f.get("value")
    have = st["attributes"].get(f["attribute"]) if f.get("attribute") else st["state"]
    if op in ("in", "not in"):
        want = [str(w) for w in want] if isinstance(want, list) else str(want)
        return (str(have) in want) == (op == "in")
    if op == "regex":
        return bool(re.search(str(want), str(have)))
    if have is None:
        return op == "!="
    a, b = as_number(have), as_number(want)
    if a is None or b is None:
        a, b = str(have), str(want)
    return {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}.get(op, False)


def entity_filter_card(ctx, cfg):
    keep = []
    for e in cfg.get("entities") or []:
        eid = e if isinstance(e, str) else e.get("entity")
        own = e if isinstance(e, dict) else {}
        st = ctx.st(eid)
        if not st:
            continue
        filters = own.get("state_filter")
        conds = None if filters else own.get("conditions") or cfg.get("conditions")
        if conds:
            ok = check_conditions(ctx, conds, eid)
        else:
            filters = filters or cfg.get("state_filter")
            ok = not filters or any(state_filter(st, f) for f in filters)
        if ok:
            keep.append(e)
    if not keep and cfg.get("show_empty") is False:
        return ""
    sub = dict({"type": "entities"}, **(cfg.get("card") or {}))
    sub["entities"] = keep
    return card_html(ctx, sub)


def area_card(ctx, cfg):
    area = cfg.get("area")
    ents = [eid for eid, r in ctx.d.registry.items()
            if ctx.d.entity_area(eid) == area and eid.split(".")[0] in ("light", "switch", "fan")
            and not r.get("hidden_by") and not r.get("entity_category")]
    return entities_card(ctx, {"title": ctx.d.area_names.get(area, area), "entities": sorted(ents)})


SAFE_CSS_VALUE = re.compile(r"^[^;{}<>\"\\]*$")
SAFE_CSS_PROP = re.compile(r"^[a-z][a-z-]*$")


def element_style(style, default_center=True):
    """picture-elements 'style' dict -> inline CSS old browsers understand. Returns (css, icon_px)."""
    style = dict(style or {}) if isinstance(style, dict) else {}
    icon_px = None
    out = ["position:absolute"]
    if default_center and "transform" not in style:
        style["transform"] = "translate(-50%,-50%)"
    for k, v in style.items():
        k = str(k).strip().lower()
        v = str(v).strip()
        if not SAFE_CSS_VALUE.match(v):
            continue
        if k == "--mdc-icon-size":
            m = re.match(r"^(\d+(?:\.\d+)?)px$", v)
            icon_px = float(m.group(1)) if m else icon_px
            continue
        if not SAFE_CSS_PROP.match(k):
            continue  # other custom properties
        if k == "aspect-ratio":
            continue
        out.append("%s:%s" % (k, v))
        if k in ("transform", "transform-origin"):
            out.append("-webkit-%s:%s" % (k, v))
    # aspect-ratio is too new: a square from a % width gets a padding of the same %.
    ar = str(style.get("aspect-ratio", "")).replace(" ", "")
    w = str(style.get("width", ""))
    if ar in ("1", "1/1") and w.endswith("%") and "height" not in style:
        out.append("height:0;padding-top:%s" % w)
    return ";".join(out), icon_px


def picture_element(ctx, el):
    if not isinstance(el, dict):
        return ""
    t = el.get("type")
    if t == "conditional":
        if not check_conditions(ctx, el.get("conditions")):
            return ""
        return "".join(picture_element(ctx, e) for e in el.get("elements") or [])
    css, icon_px = element_style(el.get("style"))
    title = (' title="%s"' % E(el["title"])) if el.get("title") else ""
    eid = el.get("entity")

    def icon_svg(svg):
        if icon_px is None:
            return svg
        if icon_px <= 0:
            return ""
        return svg.replace('class="ic"', 'class="ic" style="width:%gpx;height:%gpx"' % (icon_px, icon_px), 1)

    if t == "icon":
        inner = icon_svg(ctx.icon(None, el.get("icon")))
        default = "none"
    elif t == "state-icon":
        inner = '<span class="%s">%s</span>' % ("peon" if ctx.is_on(eid) else "", icon_svg(ctx.icon(eid, el.get("icon"))))
        default = "more-info"
    elif t == "state-label":
        inner = E(el.get("prefix", "")) + ctx.state_html(eid, el.get("attribute")) + E(el.get("suffix", ""))
        default = "none"
    elif t == "state-badge":
        inner = '<span class="chip">%s<span class="bs">%s</span></span>' % (ctx.icon(eid), ctx.state_html(eid))
        default = "none"
    elif t in ("service-button", "action-button"):
        svc = el.get("action") or el.get("service") or ""
        if "." not in svc:
            return ""
        dom, name = svc.split(".", 1)
        act = {"domain": dom, "service": name, "data": el.get("data") or el.get("service_data") or {},
               "target": el.get("target") or {}}
        return '<div class="pel-el" style="%s">%s</div>' % (E(css), post_button(ctx, act, E(el.get("title", "")), "pill"))
    elif t == "image":
        img = el.get("image") or (("/api/camera_proxy/%s" % el["camera_image"]) if el.get("camera_image") else "")
        if not img:
            return ""
        inner = '<img src="%s" alt="">' % E(ctx.image(img))
        default = "none"
    else:
        return ""  # custom elements can't run here
    tap = resolve_tap(ctx, el, eid, default=default)
    if tap and tap[0] == "link" and tap[1] == "#":
        tap = None
    if tap:
        return '<div class="pel-el" style="%s"%s>%s</div>' % (E(css), title, wrap_tap(ctx, tap, inner, "pel-in"))
    return '<div class="pel-el" style="%s"%s>%s</div>' % (E(css), title, inner)


def picture_elements_card(ctx, cfg):
    if cfg.get("image"):
        pic = '<img src="%s" alt="">' % E(ctx.image(cfg["image"]))
    else:
        pic = entity_img(ctx, cfg.get("camera_image") or cfg.get("entity"))
    els = "".join(picture_element(ctx, e) for e in cfg.get("elements") or [])
    cap = ('<span class="pcap">%s</span>' % E(cfg["title"])) if cfg.get("title") else ""
    return '<div class="card picture pel">%s%s%s</div>' % (pic, els, cap)


def entity_ids(items):
    out = []
    for e in items or []:
        eid = e if isinstance(e, str) else (e.get("entity") if isinstance(e, dict) else None)
        if eid:
            out.append(eid)
    return out


def history_series(ctx, eids, hours):
    """[(eid, [(t, state), ...])] for the last `hours`, ending with the current state."""
    for eid in eids:
        ctx.st(eid)  # refresh the card when they change
    hours = float(hours)
    data = ctx.data(("history", tuple(sorted(eids)), hours), 300) or {}
    now = ctx.now.timestamp()
    out = []
    for eid in eids:
        rows = list(data.get(eid) or [])
        cur = ctx.state(eid)
        rows.append((now, cur))
        numeric = []
        for ts, s in rows:
            try:
                v = float(s)
            except (TypeError, ValueError):
                v = s
            # "nan" and "inf" parse as numbers but can't be drawn
            numeric.append((float(ts), v if not isinstance(v, float) or math.isfinite(v) else s))
        out.append((eid, numeric))
    return out


def is_numeric_entity(ctx, eid):
    a = ctx.attrs(eid)
    return bool(a.get("unit_of_measurement") or a.get("state_class")) and "options" not in a


STATE_COLORS = {"on": "#ffb74d", "off": "#3a434e", "home": "#ffb74d", "not_home": "#3a434e", "playing": "#ffb74d",
                "unavailable": "#20262d", "unknown": "#20262d", "open": "#ffb74d", "closed": "#3a434e",
                "locked": "#3a434e", "unlocked": "#ffb74d", "idle": "#3a434e", "paused": "#7f9fbf"}


def state_color(state):
    if state in STATE_COLORS:
        return STATE_COLORS[state]
    return charts.color(int(hashlib.md5(str(state).encode()).hexdigest()[:6], 16))


def history_graph_card(ctx, cfg):
    hours = float(cfg.get("hours_to_show") or 24)
    ents = cfg.get("entities") or []
    eids = entity_ids(ents)
    names = graph_names(ctx, ents)
    series = history_series(ctx, eids, hours)
    now = ctx.now.timestamp()
    t0 = now - hours * 3600
    parts = [card_title(cfg)]
    by_unit = {}
    rows = []
    for i, (eid, pts) in enumerate(series):
        if is_numeric_entity(ctx, eid):
            by_unit.setdefault(ctx.unit(eid), []).append((eid, [(t, v) for t, v in pts if isinstance(v, float)]))
        else:
            segs = []
            for j, (ts, s) in enumerate(pts):
                end = pts[j + 1][0] if j + 1 < len(pts) else now
                if segs and segs[-1][3] == ctx.tstate(eid, s):
                    segs[-1] = (segs[-1][0], end, segs[-1][2], segs[-1][3])
                else:
                    segs.append((ts, end, state_color(s), ctx.tstate(eid, s)))
            rows.append((E(names[eid]), segs))
    ci = 0
    for unit, group in by_unit.items():
        lines = []
        legend = []
        for eid, pts in group:
            col = charts.color(ci)
            ci += 1
            lines.append((col, pts))
            legend.append('<span class="lg"><i style="background:%s"></i>%s <b>%s</b></span>' % (
                col, E(names[eid]), ctx.state_html(eid)))
        parts.append('<div class="legend">%s</div>%s' % ("".join(legend), charts.line_chart(
            lines, t0, now, unit, 150, xs=x_ticks(ctx, t0, now), fmt=ctx.group_digits)))
    if rows:
        parts.append(charts.timeline(rows, t0, now))
        parts.append(time_axis(ctx, t0, now))
    return '<div class="card history">%s</div>' % "".join(parts)


def time_axis(ctx, t0, t1):
    def lab(ts):
        d = ctx.local(datetime.fromtimestamp(ts, timezone.utc))
        return d.strftime("%H:%M") if t1 - t0 <= 86400 * 1.5 else "%d %s" % (d.day, ctx.months()[d.month - 1])
    return '<div class="taxis"><span>%s</span><span>%s</span><span>%s</span></div>' % (
        lab(t0), lab((t0 + t1) / 2), E(ctx.t("now")))


def x_ticks(ctx, t0, t1, most=4):
    """Round local times between t0 and t1 for a chart: [(epoch seconds, label), ...]."""
    a = ctx.local(datetime.fromtimestamp(t0, timezone.utc))
    b = ctx.local(datetime.fromtimestamp(t1, timezone.utc))
    midnight = a.replace(hour=0, minute=0, second=0, microsecond=0)
    days = (t1 - t0) / 86400.0
    if days > 60:
        months = (b.year - a.year) * 12 + b.month - a.month
        step = next(s for s in (1, 2, 3, 6, 12, 24, 60, 1200) if months // s <= most)
        out = []
        for k in range(step, months + 1, step):
            y, m = divmod(a.month - 1 + k, 12)
            out.append((midnight.replace(year=a.year + y, month=m + 1, day=1), str(a.year + y) if step >= 12 else ctx.months()[m]))
    elif days > 1.5:
        step = next(s for s in (1, 2, 3, 5, 7, 10, 14, 21, 30) if days / s <= most)
        out = [(midnight + timedelta(days=k), None) for k in range(step, int(days) + 2, step)]
        out = [(d, "%d %s" % (d.day, ctx.months()[d.month - 1])) for d, _ in out]
    else:
        hours = days * 24
        step = next(s for s in (0.25, 0.5, 1, 2, 3, 4, 6, 8, 12) if hours / s <= most)
        out = [midnight + timedelta(hours=step * k) for k in range(1, int(48 / step) + 1)]
        out = [(d, d.strftime("%H:%M")) for d in out]
    return [(d.timestamp(), name) for d, name in out if t0 <= d.timestamp() <= t1]


def graph_names(ctx, ents):
    """The names in a graph: the one set for the sensor in the card, else the entity's name, as in HA."""
    own = {e["entity"]: e.get("name") for e in ents if isinstance(e, dict) and e.get("entity")}
    return {eid: str(ctx.name(eid, own.get(eid))) for eid in entity_ids(ents)}


def statistics_graph_card(ctx, cfg):
    days = float(cfg.get("days_to_show") or 30)
    period = cfg.get("period") or ("5minute" if days <= 1 else "hour" if days <= 3 else "day" if days <= 60 else "month")
    types = tuple(cfg.get("stat_types") or ["mean", "min", "max"])
    ents = cfg.get("entities") or []
    eids = entity_ids(ents)
    for eid in eids:
        ctx.st(eid)
    data = ctx.data(("stats", tuple(eids), period, days, types), 1800) or {}
    starts = sorted({r.get("start") for eid in eids for r in data.get(eid) or [] if r.get("start") is not None})
    idx = {s: i for i, s in enumerate(starts)}
    names = graph_names(ctx, ents)
    bar = cfg.get("chart_type") == "bar"
    # Like HA: a sensor has one colour. Its lowest and highest values are paler, with the space between them shaded.
    order = [t for t in ("min", "mean", "max") if t in types] + [t for t in types if t not in ("min", "mean", "max")]
    colors = 0
    lines, bands, bars, legend = [], [], [], []
    for eid in eids:
        found = {}
        for st in order:
            vals = [None] * len(starts)
            for r in data.get(eid) or []:
                if r.get(st) is not None and r.get("start") in idx:
                    vals[idx[r["start"]]] = float(r[st])
            if any(v is not None for v in vals):
                found[st] = vals
        shared = None
        for st in [t for t in order if t in found]:
            if st in ("min", "mean", "max") and shared:
                col = shared
            else:
                col = charts.color(colors)
                colors += 1
                if st in ("min", "mean", "max"):
                    shared = col
            pale = st in ("min", "max") and ("mean" in found or "min" in found and "max" in found)
            pts = [(starts[i] / 1000.0, v) for i, v in enumerate(found[st]) if v is not None]
            bars.append((col, .45 if pale else 1, found[st]))
            if not (st in ("min", "max") and "min" in found and "max" in found):
                lines.append((col, pts))
            elif st == "max":
                bands.append((col, [(starts[i] / 1000.0, v) for i, v in enumerate(found["min"]) if v is not None], pts))
            legend.append('<span class="lg"><i style="background:%s%s"></i>%s</span>' % (
                col, ";opacity:.45" if pale else "",
                E(names[eid] + ("" if len(types) == 1 else " (%s)" % st))))
    unit = ctx.unit(eids[0]) if eids else ""
    if bar:
        def lab(ms):
            d = ctx.local(datetime.fromtimestamp(ms / 1000.0, timezone.utc))
            return d.strftime("%H:%M") if period in ("5minute", "hour") and days <= 1 else \
                ctx.months()[d.month - 1] if period == "month" else "%d %s" % (d.day, ctx.months()[d.month - 1])
        every = max(1, -(-len(starts) // 4))
        periods = [lab(s) if (i - every // 2) % every == 0 else None for i, s in enumerate(starts)]
        chart = charts.bar_chart(bars, unit, 150, periods, ctx.group_digits)
    else:
        t0 = (starts[0] / 1000.0) if starts else 0
        t1 = (starts[-1] / 1000.0) if starts else 1
        chart = charts.line_chart(lines, t0, t1, unit, 150, bands=bands, xs=x_ticks(ctx, t0, t1), fmt=ctx.group_digits)
    return '<div class="card history">%s<div class="legend">%s</div>%s</div>' % (card_title(cfg), "".join(legend), chart)


PERIOD_NAMES = {"day": "today", "week": "this_week", "month": "this_month", "year": "this_year"}


def statistic_card(ctx, cfg):
    eid = cfg.get("entity")
    stat_type = cfg.get("stat_type") or "change"
    period = cfg.get("period") or {"calendar": {"period": "day"}}
    ctx.st(eid)
    v = ctx.data(("statistic", eid, json.dumps(period, sort_keys=True), stat_type), 600)
    label = ctx.t("selected_period")
    cal = period.get("calendar") if isinstance(period, dict) else None
    if isinstance(cal, dict) and not cal.get("offset"):
        label = ctx.t(PERIOD_NAMES.get(cal.get("period"), "selected_period"))
    unit = cfg.get("unit") or ctx.unit(eid)
    val = E(charts.fmt_num(float(v))) if isinstance(v, (int, float)) else "–"
    if unit:
        val += "<small> %s</small>" % E(unit)
    return ('<div class="card sensor"><div class="shead"><span class="sname">%s</span>%s</div>'
            '<div class="sval">%s</div><div class="sec">%s</div></div>') % (
        E(ctx.name(eid, cfg.get("name"))), ctx.icon(eid, cfg.get("icon")), val, E(label))


def event_time(ev, key):
    v = ev.get(key) or {}
    if isinstance(v, str):
        v = {"dateTime": v} if "T" in v else {"date": v}
    if v.get("dateTime"):
        return parse_dt(v["dateTime"]), False
    if v.get("date"):
        try:
            return datetime.strptime(v["date"], "%Y-%m-%d"), True
        except ValueError:
            return None, True
    return None, False


def calendar_card(ctx, cfg):
    ents = cfg.get("entities") or []
    eids = entity_ids(ents)
    cols = {}
    for i, e in enumerate(ents):
        eid = e if isinstance(e, str) else e.get("entity")
        cols[eid] = (e.get("color") if isinstance(e, dict) else None) or charts.color(i)
        ctx.st(eid)
    events = ctx.data(("calendar", tuple(eids), 14), 900) or []
    today = ctx.local(ctx.now).date()
    items = []
    for ev in events:
        start, all_day = event_time(ev, "start")
        if not start:
            continue
        day = start.date() if all_day else ctx.local(start).date()
        end, _ = event_time(ev, "end")
        if all_day:
            when = ctx.t("all_day")
        else:
            s = ctx.local(start)
            when = "%02d:%02d" % (s.hour, s.minute)
            if end:
                e2 = ctx.local(end)
                when += "–%02d:%02d" % (e2.hour, e2.minute)
        # An event from an earlier day shows while it goes on. The end of an all-day event is the day after it.
        if day < today and not (end and (end.date() > today if all_day else end > ctx.now)):
            continue
        items.append((max(day, today), 0 if all_day else 1, when, ev))
    items.sort(key=lambda x: (x[0], x[1], x[2]))
    out = []
    last = None
    for day, _, when, ev in items[:25]:
        if day != last:
            delta = (day - today).days
            label = ctx.t("today") if delta == 0 else ctx.t("tomorrow") if delta == 1 \
                else "%s %d %s" % (ctx.days()[day.weekday()], day.day, ctx.months()[day.month - 1])
            out.append('<div class="rsection">%s</div>' % E(label))
            last = day
        out.append('<div class="row cal"><span class="cdot" style="background:%s"></span><span class="rname">%s'
                   '<span class="rsec">%s · %s</span></span></div>' % (
                       E(cols.get(ev.get("calendar"), "#4dd0c4")), E(ev.get("summary") or ""), E(when),
                       E(ctx.name(ev.get("calendar")))))
    if not out:
        out.append('<div class="row empty">%s</div>' % E(ctx.t("no_events")))
    return '<div class="card entities">%s%s</div>' % (card_title(cfg), "".join(out))


def logbook_message(ctx, eid, state):
    dom = eid.split(".")[0]
    if dom == "binary_sensor":
        return ctx.tstate(eid, state)
    if state == "on":
        return ctx.t("turned_on")
    if state == "off":
        return ctx.t("turned_off")
    if state in ("unavailable", "unknown"):
        return ctx.t("became", ctx.tstate(eid, state).lower())
    return ctx.t("changed_to", ctx.tstate(eid, state))


def logbook_card(ctx, cfg):
    hours = float(cfg.get("hours_to_show") or 24)
    target = (cfg.get("target") or {}).get("entity_id") or cfg.get("entities") or []
    eids = [target] if isinstance(target, str) else entity_ids(target)
    for eid in eids:
        ctx.st(eid)
    rows = ctx.data(("logbook", tuple(eids), hours), 30) or []
    out = []
    for r in sorted(rows, key=lambda r: r.get("when") or 0, reverse=True)[:15]:
        eid = r.get("entity_id")
        if not eid:
            continue
        msg = r.get("message") or logbook_message(ctx, eid, r.get("state"))
        d = datetime.fromtimestamp(float(r.get("when") or 0), timezone.utc)
        out.append('<div class="row"><span class="ricon">%s</span><span class="rname">%s <span class="lbmsg">%s</span>'
                   '<span class="rsec">%s</span></span></div>' % (
                       ctx.icon(eid, None, r.get("state")), E(ctx.name(eid, r.get("name"))), E(msg), ctx.rel_html(d)))
    if not out:
        out.append('<div class="row empty">%s</div>' % E(ctx.t("nothing_hours", hours)))
    return '<div class="card entities">%s%s</div>' % (card_title(cfg), "".join(out))


def slideshow_card(ctx, cfg):
    """LundiNord/diashow-card. The page's script asks /slides/<id> for the list
    of pictures and changes them; the server fetches and shrinks each picture."""
    folder, images = cfg.get("folder") or "", cfg.get("images") or []
    if not isinstance(images, list):
        return '<div class="card note">%s</div>' % E(ctx.t("slides_image_list"))
    images = [str(i) for i in images if i]
    if not folder and not images:
        return '<div class="card note">%s</div>' % E(ctx.t("slides_no_source"))

    def num(key, default, lowest):
        try:
            return max(lowest, float(cfg[key]))
        except (KeyError, TypeError, ValueError):
            return default
    source = {"folder": str(folder), "subfolders": bool(cfg.get("subfolders")), "images": images}
    sid = h12(source)
    ctx.slides[sid] = source
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:[:/]\s*(\d+(?:\.\d+)?)\s*)?$", str(cfg.get("aspect_ratio") or "16/9"))
    w, h = (float(m.group(1)), float(m.group(2) or 1)) if m else (16.0, 9.0)
    rows = (cfg.get("grid_options") or {}).get("rows")
    if isinstance(rows, (int, float)) and not isinstance(rows, bool) and rows > 0:
        size = "height:%dpx" % (rows * 64 - 8)   # as in HA's sections: rows of 56px with 8px between them
    else:
        size = "padding-top:%.2f%%" % (h / w * 100 if w and h else 56.25)
    fade = "opacity %gs ease-in-out" % num("fade", 1.0, 0.0)
    img = '<img alt="" style="object-fit:%s;-webkit-transition:%s;transition:%s">' % (
        "contain" if cfg.get("fit") == "contain" else "cover", fade, fade)
    return ('<div class="card dia" data-slides="%s" data-interval="%g"%s><div class="diabox" style="%s">%s%s'
            '<p class="diamsg">%s</p></div></div>') % (
        sid, num("interval", 10.0, 1.0), ' data-shuffle="1"' if cfg.get("shuffle") else "", size, img, img,
        E(ctx.t("loading")))


def iframe_card(ctx, cfg):
    url = cfg.get("url") or ""
    if not re.match(r"^(https?:)?/", url):
        return '<div class="card note">%s</div>' % E(ctx.t("webpage_no_url"))
    ratio = str(cfg.get("aspect_ratio") or "50%")
    m = re.match(r"^(\d+(?:\.\d+)?)%$", ratio)
    if not m:
        m2 = re.match(r"^(\d+(?:\.\d+)?)\s*[:x/]\s*(\d+(?:\.\d+)?)$", ratio)
        ratio = "%.2f%%" % (float(m2.group(2)) / float(m2.group(1)) * 100) if m2 else "50%"
    return ('<div class="card iframe">%s<div class="ifr" style="padding-top:%s"><iframe src="%s" frameborder="0">'
            '</iframe></div></div>') % (card_title(cfg), E(ratio), E(url))


def fallback_card(ctx, cfg):
    """Custom or unsupported card: show its entities if it has any."""
    t = cfg.get("type", "?")
    ents = cfg.get("entities")
    if isinstance(ents, list) and ents:
        rows = []
        for e in ents:
            if isinstance(e, str) or (isinstance(e, dict) and "entity" in e):
                rows.append(e)
        if rows:
            return entities_card(ctx, {"title": cfg.get("title") or cfg.get("name"), "entities": rows})
    if isinstance(cfg.get("entity"), str) and "." in cfg["entity"]:
        return tile_card(ctx, {"entity": cfg["entity"], "name": cfg.get("name")})
    if isinstance(cfg.get("cards"), list):
        return stack_card(ctx, cfg, "vertical")
    if cfg.get("area"):
        return area_card(ctx, cfg)
    return '<div class="card note">%s isn\'t available on this screen</div>' % E(t)


# --------------------------------------------------------------------------
# M3 Cards (custom:m3-*), the parts that make sense on an old tablet


def m3_rgb(name):
    """An M3 colour name ('primary', 'deep-purple', '#e91e63', ...) -> (r, g, b) or None."""
    if not name or name in ("none", "default", "disabled"):
        return None
    if name == "primary":
        return (255, 183, 77)  # the app's accent, as for any "on" state
    return color_rgb(name)


def m3_chip(ctx, b):
    eid = b.get("entity")
    if b.get("visibility") and not check_conditions(ctx, b["visibility"], eid):
        return ""
    st = ctx.state(eid) if eid else None
    rgb = None
    if b.get("state_colors") and eid:
        rgb = m3_rgb((b["state_colors"] or {}).get(st))
    elif b.get("color") and (not eid or ctx.is_on(eid)):
        rgb = m3_rgb(b["color"])
    on = bool(rgb) or (eid and not b.get("state_colors") and ctx.is_on(eid))
    parts = []
    if b.get("show_icon", True) and (b.get("icon") or eid):
        parts.append(ctx.icon(eid, b.get("icon")))
    name = ctx.name(eid, b.get("name")) or ""
    if name:
        parts.append('<span class="bn">%s</span>' % E(name))
    if b.get("show_state", True) and eid:
        parts.append('<span class="bs">%s</span>' % ctx.state_html(eid))
    style = "color:rgb(%d,%d,%d);background:rgba(%d,%d,%d,.18);border-color:rgba(%d,%d,%d,.5)" % (rgb * 3) if rgb else ""
    tap = resolve_tap(ctx, b, eid, default="toggle" if eid else "none")
    return wrap_tap(ctx, tap, "".join(parts), "chip m3c" + (" on" if on else ""), style)


def m3_chips_card(ctx, cfg):
    chips = "".join(m3_chip(ctx, b) for b in cfg.get("buttons") or [])
    if not chips:
        return ""
    return '<div class="card m3chips%s">%s</div>' % ("" if cfg.get("wrap", True) else " nowrap", chips)


def m3_heading_card(ctx, cfg):
    return heading_card(ctx, {"heading": cfg.get("title") or cfg.get("heading") or "", "icon": cfg.get("icon"),
                              "heading_style": "subtitle" if cfg.get("style") == "subtitle" else "title",
                              "tap_action": cfg.get("tap_action")})


MP_VOLUME_SET, MP_VOLUME_STEP, MP_TURN_ON, MP_TURN_OFF = 4, 1024, 128, 256
MP_SHUFFLE, MP_REPEAT = 32768, 262144


def volume_step(*settings):
    """The first valid step size in percent, or 2, as a part of the full volume."""
    for value in settings:
        try:
            if 0 < float(value) <= 100:
                return float(value) / 100
        except (TypeError, ValueError):
            pass
    return 0.02


def m3_volume_row(ctx, eid, a, size=None):
    sf = int(a.get("supported_features") or 0)
    if a.get("volume_level") is None or not sf & (MP_VOLUME_SET | MP_VOLUME_STEP):
        return ""
    target = {"entity_id": eid}
    size = size or volume_step()

    def vol(step):
        return {"domain": "media_player", "service": "volume_set", "target": target, "volume_delta": step}
    return '<div class="frow">%s<span class="fval">%d%%</span>%s</div>' % (
        post_button(ctx, vol(-size), ctx.icon(None, "mdi:volume-minus"), "fbtn"),
        round(float(a["volume_level"]) * 100),
        post_button(ctx, vol(size), ctx.icon(None, "mdi:volume-plus"), "fbtn"))


def media_buttons(ctx, eid, shuffle=True, repeat=True, prev=True, nxt=True):
    """Round buttons for what the player supports. Empty while it's off."""
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    sf = int(a.get("supported_features") or 0)
    target = {"entity_id": eid}
    btns = []
    if st not in ("off", "unavailable", "unknown"):
        if shuffle and sf & MP_SHUFFLE:
            btns.append(post_button(ctx, {"domain": "media_player", "service": "shuffle_set", "target": target,
                                          "data": {"shuffle": not a.get("shuffle")}},
                                    ctx.icon(None, "mdi:shuffle" if a.get("shuffle") else "mdi:shuffle-disabled"),
                                    "roundbtn small" + (" sel" if a.get("shuffle") else "")))
        if prev and sf & MP_PREVIOUS:
            btns.append(post_button(ctx, {"domain": "media_player", "service": "media_previous_track", "target": target},
                                    ctx.icon(None, "mdi:skip-previous"), "roundbtn small"))
        btns.append(post_button(ctx, {"domain": "media_player", "service": "media_play_pause", "target": target},
                                ctx.icon(None, "mdi:pause" if st == "playing" else "mdi:play"), "roundbtn"))
        if nxt and sf & MP_NEXT:
            btns.append(post_button(ctx, {"domain": "media_player", "service": "media_next_track", "target": target},
                                    ctx.icon(None, "mdi:skip-next"), "roundbtn small"))
        if repeat and sf & MP_REPEAT:
            rep_next = {"off": "all", "all": "one", "one": "off"}.get(a.get("repeat") or "off", "off")
            btns.append(post_button(ctx, {"domain": "media_player", "service": "repeat_set", "target": target,
                                          "data": {"repeat": rep_next}},
                                    ctx.icon(None, {"one": "mdi:repeat-once", "all": "mdi:repeat"}.get(a.get("repeat"), "mdi:repeat-off")),
                                    "roundbtn small" + (" sel" if a.get("repeat") in ("one", "all") else "")))
    return btns


def m3_media_card(ctx, cfg):
    """m3-media-card: the playing room's cover, title and controls, plus which rooms play.

    The card in HA follows the room that plays and lets you pick one; here it
    shows the first of its players that plays (else one that is paused, else
    its own entity), and the room chips show which rooms are on.
    """
    players = [p if isinstance(p, dict) else {"entity": p} for p in cfg.get("players") or []]
    players = [p for p in players if p.get("entity")]
    eid = cfg.get("entity") or (players[0]["entity"] if players else None)
    if not eid:
        return '<div class="card note">m3-media-card without an entity</div>'
    if cfg.get("volume_only"):
        return m3_volume_card(ctx, cfg, eid)
    pick = None
    for want in ("playing", "paused"):
        for p in players:
            if ctx.state(p["entity"]) == want:
                pick = p
                break
        if pick:
            break
    if pick:
        eid = pick["entity"]
    else:
        pick = next((p for p in players if p["entity"] == eid), {})
    st = ctx.state(eid)
    if cfg.get("hide_when_idle") and st not in ("playing", "paused"):
        return ""
    a = ctx.attrs(eid)
    room = ctx.name(eid, pick.get("name") or cfg.get("name"))
    title = a.get("media_title") or ""
    artist = a.get("media_artist") or a.get("media_album_name") or ""
    active = st in ("playing", "paused")
    art = ""
    if a.get("entity_picture") and active:
        art = '<img class="m3art" src="%s" alt="">' % E(ctx.image(a["entity_picture"]))
    btns = media_buttons(ctx, eid, shuffle=cfg.get("show_shuffle_repeat"), repeat=cfg.get("show_shuffle_repeat"))
    head = '<div class="m3head">%s<span class="m3room">%s</span><span class="sec">%s</span></div>' % (
        ctx.icon(eid, pick.get("icon") or cfg.get("icon")), E(room), E(ctx.tstate(eid)))
    if active and title:
        text = '<div class="m3title">%s</div><div class="sec">%s</div>' % (E(title), E(artist))
    else:
        text = '<div class="m3title idle">%s</div>' % E(ctx.t("nothing_playing") if not active else ctx.tstate(eid))
    vol = m3_volume_row(ctx, eid, a) if cfg.get("show_volume", True) and st not in ("off", "unavailable") else ""
    rooms = ""
    if len(players) > 1:
        chips = []
        for p in players:
            pst = ctx.state(p["entity"])
            on = pst in ("playing", "paused")
            chips.append('<span class="chip m3c%s%s">%s<span class="bn">%s</span></span>' % (
                " on" if pst == "playing" else "", " cur" if p["entity"] == eid and on else "",
                ctx.icon(p["entity"], p.get("icon")), E(ctx.name(p["entity"], p.get("name")))))
        rooms = '<div class="m3rooms">%s</div>' % "".join(chips)
    return '<div class="card m3media%s">%s%s<div class="m3body">%s<div class="mbtns2 m3btns">%s</div>%s</div>%s</div>' % (
        " has-art" if art else "", head, art, text, "".join(btns), vol, rooms)


def m3_volume_card(ctx, cfg, eid):
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    sf = int(a.get("supported_features") or 0)
    sub = a.get("source") if cfg.get("volume_only_title") == "source" and a.get("source") else ctx.tstate(eid)
    icon = ctx.icon(eid, cfg.get("icon"))
    if cfg.get("icon_toggle") and sf & (MP_TURN_ON | MP_TURN_OFF):
        svc_name = "turn_off" if st not in ("off", "standby", "unavailable") else "turn_on"
        icon = post_button(ctx, {"domain": "media_player", "service": svc_name, "target": {"entity_id": eid}},
                           icon, "ibox")
    else:
        icon = '<span class="ibox">%s</span>' % icon
    on = st not in ("off", "standby", "unavailable", "unknown")
    vol = m3_volume_row(ctx, eid, a) if on else ""
    return ('<div class="card tile m3vol%s"><div class="trow">%s<div class="tbody"><span class="txt">'
            '<span class="nm">%s</span><span class="sec">%s</span></span></div></div>%s</div>') % (
        " on" if on else "", icon, E(ctx.name(eid, cfg.get("name"))), E(sub or ""), vol)


# --------------------------------------------------------------------------
# Maxi Media Player (custom:maxi-media-player)

MP_GROUPING = 524288
MAXI_SECTIONS = {"player", "groups", "grouping", "volumes"}  # the others need Home Assistant's own frontend


def maxi_players(ctx, cfg):
    """The card's players: an integration's, the listed ones, or all except the listed ones."""
    listed = [e if isinstance(e, str) else (e or {}).get("entity") or (e or {}).get("player") for e in cfg.get("entities") or []]
    listed = [e for e in listed if e]
    if not cfg.get("entityPlatform") and not cfg.get("excludeItemsInEntitiesList"):
        return listed
    out = []
    for eid in ctx.d.states:
        r = ctx.reg(eid)
        if not eid.startswith("media_player.") or r.get("hidden_by") or r.get("disabled_by"):
            continue
        if cfg.get("entityPlatform") and r.get("platform") != cfg["entityPlatform"]:
            continue
        if not (cfg.get("excludeItemsInEntitiesList") and eid in listed):
            out.append(eid)
    return sorted(out, key=lambda e: ctx.name(e).lower())


def maxi_replace(text, pattern, replacement):
    if not pattern:
        return text
    try:
        return re.sub(pattern, lambda m: replacement or "", text)
    except re.error:  # valid in JavaScript only
        return text


def maxi_name(ctx, cfg, eid):
    name = str(ctx.name(eid, cfg.get("entityName")))
    return maxi_replace(name, cfg.get("entityNameRegexToReplace"), cfg.get("entityNameReplacement")).strip() or ctx.name(eid)


def maxi_media_card(ctx, cfg):
    """Player, player choice, grouping and volumes of the Maxi Media Player card.

    The chosen player is in the page address (like an open light panel), so
    several of these cards on one view follow the same choice.
    """
    players = maxi_players(ctx, cfg)
    if not players:
        return '<div class="card note">%s</div>' % E(ctx.t("maxi_no_players"))
    chosen = cfg.get("sections")
    want = set(chosen or MAXI_SECTIONS)
    if not want & MAXI_SECTIONS:
        return '<div class="card note">%s</div>' % E(ctx.t("maxi_section", ", ".join(str(s) for s in chosen).capitalize()))
    if ctx.more in players:
        eid = ctx.more
    else:
        eid = cfg.get("entityId") if cfg.get("entityId") in players else None
        for state in ("playing", "paused"):
            eid = eid or next((p for p in players if ctx.state(p) == state), None)
        eid = eid or players[0]
        lead = (ctx.attrs(eid).get("group_members") or [None])[0]
        eid = lead if lead in players else eid
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    members = [m for m in a.get("group_members") or [] if m in players or cfg.get("allowGroupMembersOutsideOfEntities")]
    opt = cfg.get("player") or {}
    step = volume_step(opt.get("volumeStepSize"), cfg.get("volumeStepSize"))
    out = [card_title(cfg)]
    if "player" in want:
        active = st in ("playing", "paused")
        if not opt.get("hideEntityName") and not opt.get("hideHeader"):
            more = len([m for m in members if m != eid])
            out.append('<div class="m3head">%s<span class="m3room">%s</span><span class="sec">%s</span></div>' % (
                ctx.icon(eid), E(maxi_name(ctx, cfg, eid) + (" + %d" % more if more else "")), E(ctx.tstate(eid))))
        if a.get("entity_picture") and active and not (opt.get("artwork") or {}).get("hide"):
            out.append('<img class="m3art" src="%s" alt="">' % E(ctx.image(a["entity_picture"])))
        if not opt.get("hideHeader"):
            title = maxi_replace(str(a.get("media_title") or ""), cfg.get("mediaTitleRegexToReplace"), cfg.get("mediaTitleReplacement"))
            if active and title:
                artist = " · ".join(x for x in (a.get("media_artist"), a.get("media_album_name")) if x)
                out.append('<div class="m3title">%s</div>' % E(title))
                if artist and not opt.get("hideArtistAlbum"):
                    out.append('<div class="sec">%s</div>' % E(artist))
            else:
                out.append('<div class="m3title idle">%s</div>' % E(opt.get("labelWhenNoMediaIsSelected") or ctx.t("nothing_playing")))
        if not opt.get("hideControls"):
            btns = media_buttons(ctx, eid, not opt.get("hideControlShuffleButton"), not opt.get("hideControlRepeatButton"),
                                 not opt.get("hideControlPrevTrackButton"), not opt.get("hideControlNextTrackButton"))
            if st == "off" and int(a.get("supported_features") or 0) & MP_TURN_ON and not opt.get("hideControlPowerButton"):
                btns = [post_button(ctx, {"domain": "media_player", "service": "turn_on", "target": {"entity_id": eid}},
                                    ctx.icon(None, "mdi:power"), "roundbtn")]
            if btns:
                out.append('<div class="mbtns2 m3btns">%s</div>' % "".join(btns))
            if not opt.get("hideVolume") and st not in ("off", "unavailable", "unknown"):
                vol = opt.get("volumeEntityId") or eid
                out.append(m3_volume_row(ctx, vol, ctx.attrs(vol), step))
    if "groups" in want and len(players) > 1:
        out.append('<div class="plabel">%s</div><div class="m3rooms">%s</div>' % (E(ctx.t("players")), "".join(
            wrap_tap(ctx, ("link", ctx.more_href(p)), "%s<span class=\"bn\">%s</span>" % (ctx.icon(p), E(maxi_name(ctx, cfg, p))),
                     "chip m3c%s%s" % (" on" if ctx.state(p) == "playing" else "", " cur" if p == eid else "")) for p in players)))
    if "grouping" in want:
        out.append(maxi_grouping(ctx, cfg, eid, players, members))
    if "volumes" in want and (len(members) > 1 or (chosen and "player" not in want)):
        rows = []
        for m in members or [eid]:
            row = m3_volume_row(ctx, m, ctx.attrs(m), step)
            if row:
                rows.append('<div class="sec">%s</div>%s' % (E(maxi_name(ctx, cfg, m)), row))
        if rows:
            out.append('<div class="plabel">%s</div>%s' % (E(ctx.t("volume")), "".join(rows)))
    return '<div class="card m3media m3body">%s</div>' % "".join(out)


def maxi_grouping(ctx, cfg, eid, players, members):
    """Chips that add a player to the chosen one or take it out, and the predefined groups."""
    def can_group(p):
        return int(ctx.attrs(p).get("supported_features") or 0) & MP_GROUPING and ctx.state(p) != "unavailable"
    chips = []
    for p in players if can_group(eid) else []:
        if p == eid or not can_group(p):
            continue
        joined = p in members
        act = {"domain": "media_player", "service": "unjoin", "target": {"entity_id": p}} if joined else \
            {"domain": "media_player", "service": "join", "target": {"entity_id": eid}, "data": {"group_members": [p]}}
        chips.append(post_button(ctx, act, "%s<span class=\"bn\">%s</span>" % (
            ctx.icon(None, "mdi:check" if joined else "mdi:plus"), E(maxi_name(ctx, cfg, p))), "chip m3c" + (" on" if joined else "")))
    for g in cfg.get("predefinedGroups") or []:
        ents = [e if isinstance(e, str) else (e or {}).get("player") for e in g.get("entities") or []]
        ents = [e for e in ents if e]
        if g.get("excludeItemsInEntitiesList"):
            ents = [p for p in players if p not in ents]
        tap = None
        if g.get("tapAction"):
            tap = resolve_tap(ctx, g, None, "tapAction", "none")
        elif len(ents) > 1:
            tap = ("post", ctx.action({"domain": "media_player", "service": "join", "target": {"entity_id": ents[0]},
                                       "data": {"group_members": ents[1:]}}), "")
        if tap:
            chips.append(wrap_tap(ctx, tap, "%s<span class=\"bn\">%s</span>" % (
                ctx.icon(None, "mdi:speaker-multiple"), E(g.get("name") or ctx.t("group"))), "chip m3c"))
    return '<div class="plabel">%s</div><div class="m3rooms">%s</div>' % (E(ctx.t("play_together")), "".join(chips)) if chips else ""


CARDS = {
    "tile": tile_card, "button": button_card, "entities": entities_card, "glance": glance_card,
    "sensor": sensor_card, "entity": entity_card, "heading": heading_card, "markdown": markdown_card,
    "clock": clock_card, "weather-forecast": weather_card, "light": light_card, "thermostat": thermostat_card,
    "gauge": gauge_card, "alarm-panel": alarm_card, "todo-list": todo_card,
    "shopping-list": lambda c, cfg: todo_card(c, dict(cfg, entity=cfg.get("entity") or "todo.shopping_list")),
    "media-control": media_card, "picture": picture_card, "picture-entity": picture_entity_card,
    "picture-glance": picture_glance_card, "picture-elements": picture_elements_card,
    "horizontal-stack": lambda c, cfg: stack_card(c, cfg, "horizontal"),
    "vertical-stack": lambda c, cfg: stack_card(c, cfg, "vertical"),
    "grid": grid_card, "conditional": conditional_card, "entity-filter": entity_filter_card,
    "area": area_card, "history-graph": history_graph_card, "statistics-graph": statistics_graph_card,
    "statistic": statistic_card, "calendar": calendar_card, "logbook": logbook_card, "iframe": iframe_card,
    "custom:m3-chip-buttons-card": m3_chips_card, "custom:m3-heading-card": m3_heading_card,
    "custom:m3-media-card": m3_media_card, "custom:maxi-media-player": maxi_media_card,
    "custom:diashow-card": slideshow_card,
}
CARDS.update(energy.CARDS)


# --------------------------------------------------------------------------
# Views


PANEL_DOMAINS = {"light"}
COLOR_MODES = {"hs", "xy", "rgb", "rgbw", "rgbww"}
WHITE_PRESETS = [(2200, "white_candle"), (2700, "white_warm"), (3500, "white_soft"),
                 (4500, "white_neutral"), (5500, "white_daylight"), (6500, "white_cool")]
DEFAULT_COLORS = [(255, 59, 48), (255, 149, 0), (255, 214, 10), (52, 199, 89), (0, 199, 190),
                  (10, 132, 255), (94, 92, 230), (191, 90, 242), (255, 55, 95)]
BRIGHTNESS_STEPS = [10, 25, 50, 75, 100]


def kelvin_rgb(k):
    """Approximate colour of a white temperature (Tanner Helland's fit)."""
    import math
    t = k / 100.0
    if t <= 66:
        r = 255
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * ((t - 60) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60) ** -0.0755148492)
        b = 255
    return tuple(int(max(0, min(255, v))) for v in (r, g, b))


def favorite_rgb(fav):
    if "rgb_color" in fav or "rgbw_color" in fav or "rgbww_color" in fav:
        return tuple((fav.get("rgb_color") or fav.get("rgbw_color") or fav.get("rgbww_color"))[:3])
    if "color_temp_kelvin" in fav:
        return kelvin_rgb(fav["color_temp_kelvin"])
    if "hs_color" in fav:
        h, sat = fav["hs_color"]
        return tuple(int(v * 255) for v in colorsys.hsv_to_rgb(h / 360.0, sat / 100.0, 1))
    return (200, 200, 200)


def light_panel(ctx, eid):
    """The tablet's version of HA's light dialog: power, brightness, white and colour."""
    a = ctx.attrs(eid)
    st = ctx.state(eid)
    on = st == "on"
    modes = set(a.get("supported_color_modes") or [])
    target = {"entity_id": eid}

    def turn_on(data):
        return {"domain": "light", "service": "turn_on", "data": data, "target": target}

    parts = []
    head = ('<div class="phead"><span class="ibox">%s</span><span class="ptitle"><b>%s</b><br>%s</span>'
            '<a class="pclose" href="%s">%s</a></div>') % (
        ctx.icon(eid), E(ctx.name(eid)), ctx.state_html(eid), E(ctx.close_href()), ctx.icon(None, "mdi:close"))
    parts.append(head)
    parts.append(post_button(ctx, {"domain": "light", "service": "toggle", "target": target},
                             ctx.icon(None, "mdi:power") + " " + (ctx.t("turn_off") if on else ctx.t("turn_on")),
                             "bigbtn" + (" on" if on else "")))
    if modes - {"onoff"}:
        cur = round(a["brightness"] / 2.55) if on and a.get("brightness") else None
        pills = "".join(post_button(ctx, turn_on({"brightness_pct": p}), "%d%%" % p,
                                    "pill" + (" sel" if cur is not None and abs(cur - p) <= 3 else ""))
                        for p in BRIGHTNESS_STEPS)
        parts.append('<div class="plabel">%s</div><div class="pills">%s</div>' % (E(ctx.t("brightness")), pills))
    if "color_temp" in modes:
        lo = a.get("min_color_temp_kelvin") or 2000
        hi = a.get("max_color_temp_kelvin") or 6500
        cur_k = a.get("color_temp_kelvin") if on and a.get("color_mode") == "color_temp" else None
        sw = []
        for k, label in WHITE_PRESETS:
            k = max(lo, min(hi, k))
            r, g, b = kelvin_rgb(k)
            sel = " sel" if cur_k and abs(cur_k - k) < 250 else ""
            sw.append(post_button(ctx, turn_on({"color_temp_kelvin": k}),
                                  '<span class="dot" style="background:rgb(%d,%d,%d)"></span><span class="sl">%s</span>' % (
                                      r, g, b, E(ctx.t(label))),
                                  "swatch" + sel))
        parts.append('<div class="plabel">%s</div><div class="swatches">%s</div>' % (E(ctx.t("white")), "".join(sw)))
    if modes & COLOR_MODES:
        favs = ((ctx.reg(eid).get("options") or {}).get("light") or {}).get("favorite_colors")
        items = []
        if favs:
            for fav in favs:
                if isinstance(fav, dict) and fav:
                    items.append((favorite_rgb(fav), fav))
        else:
            items = [(c, {"rgb_color": list(c)}) for c in DEFAULT_COLORS]
        sw = "".join(post_button(ctx, turn_on(data), '<span class="dot" style="background:rgb(%d,%d,%d)"></span>' % rgb, "swatch")
                     for rgb, data in items)
        parts.append('<div class="plabel">%s</div><div class="swatches">%s</div>' % (E(ctx.t("colour")), sw))
    return ('<div class="overlay"><a class="scrim" href="%s"></a><div class="pcard">%s</div></div>'
            % (E(ctx.close_href()), "".join(parts)))


def card_columns(cfg):
    go = cfg.get("grid_options") or {}
    c = go.get("columns")
    if c is None and (cfg.get("layout_options") or {}).get("grid_columns"):
        c = cfg["layout_options"]["grid_columns"]
        c = "full" if c == "full" else int(c) * 3
    if c is None:
        c = DEFAULT_COLUMNS.get(cfg.get("type"), 12)
    if c == "full":
        return 12
    try:
        return max(1, min(12, int(c)))
    except (TypeError, ValueError):
        return 12


def card_size(cfg):
    """Rough height in HA's units (about 50px), like Home Assistant's getCardSize, for masonry columns."""
    t = cfg.get("type") or ""
    title = 2 if cfg.get("title") else 0
    ents = cfg.get("entities") or []
    if t == "tile":
        return 1 + len(cfg.get("features") or [])
    if t in ("entities", "logbook", "todo-list", "shopping-list"):
        return title + max(1, len(ents)) if t == "entities" else title + 4
    if t == "glance":
        cols = int(cfg.get("columns") or min(5, max(1, len(ents))))
        return title + 2 * max(1, -(-len(ents) // cols))
    if t in ("vertical-stack",):
        return sum(card_size(c) for c in cfg.get("cards") or [])
    if t in ("horizontal-stack", "grid"):
        return max([card_size(c) for c in cfg.get("cards") or []] or [1])
    if t == "markdown":
        return title + max(1, len(str(cfg.get("content") or "").split("\n")) // 2)
    if t in ("heading", "entity", "sensor", "clock", "button", "statistic"):
        return 2 if t != "sensor" else 3
    if t in ("history-graph", "statistics-graph"):
        return title + 4
    return {"gauge": 4, "weather-forecast": 4, "calendar": 6, "media-control": 3, "alarm-panel": 4,
            "conditional": 1, "entity-filter": 2, "custom:maxi-media-player": 10, "custom:diashow-card": 4}.get(t, energy.SIZES.get(t, 3))


def render_view(ctx, view, vid, more=None):
    """Return (layout_html, {card_id: inner_html}, css). `more` opens an entity's panel."""
    cards = {}

    def slot(cid, cfg, width_cls):
        inner = draw_shapes(card_html(ctx, cfg))
        cards[cid] = inner
        hidden = "" if inner else " hidden"
        return '<div class="cw %s%s" id="%s" data-h="%s">%s</div>' % (width_cls, hidden, cid, h12(inner), inner)

    vtype = view.get("type") or ("sections" if view.get("sections") else "masonry")
    out = []
    css = ""
    badges = view.get("badges") or []
    if badges:
        out.append(slot("vb", {"type": "heading", "heading": "", "badges": badges, "heading_style": "vbadges"}, "w12"))
    if vtype == "sections":
        secs = [s for s in view.get("sections") or []]
        maxc = int(view.get("max_columns", 4) or 4)
        # Like HA: the column count is capped by the sections' total column_span.
        n = max(1, sum(max(1, min(3, int(s.get("column_span", 1) or 1))) for s in secs))
        rules = []
        for bp, cols in ((0, 1), (600, 2), (900, 3), (1250, 4)):
            k = max(1, min(cols, maxc, n))
            r = ".sec1{width:%.4f%%}.sec2{width:%.4f%%}.sec3{width:%.4f%%}" % (
                100.0 / k, min(100.0, 200.0 / k), min(100.0, 300.0 / k))
            rules.append(r if bp == 0 else "@media (min-width:%dpx){%s}" % (bp, r))
        css = "".join(rules)
        for si, sec in enumerate(secs):
            if sec.get("visibility") and not check_conditions(ctx, sec["visibility"]):
                continue
            span = max(1, min(3, int(sec.get("column_span", 1) or 1)))
            inner = []
            sec_cards = list(sec.get("cards") or [])
            if sec.get("title") and sec.get("type") != "grid":
                sec_cards.insert(0, {"type": "heading", "heading": sec["title"]})
            for ci, c in enumerate(sec_cards):
                inner.append(slot("c%s_%d_%d" % (vid, si, ci), c, "w%d" % card_columns(c)))
            mq = screen_query(sec.get("visibility"))
            out.append('<div class="section sec%d"%s><div class="cards">%s</div></div>' % (
                span, (' data-mq="%s"' % E(mq)) if mq else "", "".join(inner)))
        layout = '<div class="sections">%s</div>' % "".join(out)
    elif vtype == "panel":
        c = (view.get("cards") or [{}])[0]
        layout = '<div class="panel">%s</div>' % slot("c%s_p" % vid, c, "w12")
    else:
        # The tablet's script sorts these into columns like HA (shortest column first).
        for ci, c in enumerate(view.get("cards") or []):
            out.append(slot("c%s_%d" % (vid, ci), c, "m").replace(
                ' id=', ' data-sz="%d" id=' % card_size(c), 1))
        layout = '<div class="masonry" data-cols="%d">%s</div>' % (
            max(1, min(4, int(view.get("max_columns", 4) or 4))), "".join(out))
    # Only entities that are on this view get a panel.
    if more and more in ctx.used and more.split(".")[0] in PANEL_DOMAINS:
        panel = draw_shapes(light_panel(ctx, more))
        cards["more"] = panel
        layout += '<div id="more" data-h="%s">%s</div>' % (h12(panel), panel)
    return layout, cards, css


def view_path(view, idx):
    return str(view.get("path") or idx)


def find_view(views, v):
    for i, view in enumerate(views):
        if v in (str(view.get("path")), str(i)):
            return i, view
    return 0, views[0] if views else {}


def render_tabs(ctx, dash, views, cur, groups=None):
    """The view tabs. groups: [(dashboard, views), ...] to show several dashboards' views
    in one tab bar (the tab_dashboards option); the current dashboard must be one of them."""
    tabs = []
    if not groups or dash not in [g[0] for g in groups]:
        groups = [(dash, views)]
    # The first tab, for the return_to_first_tab option. Subviews need it too: they show no tabs.
    home = next(("/?d=%s&v=%s" % (gdash, view_path(view, i)) for gdash, gviews in groups for i, view in enumerate(gviews or [])
                 if not view.get("subview") and view.get("visible") is not False), "")
    for gdash, gviews in groups:
        if (views[cur] if views else {}).get("subview"):
            break  # like HA: a subview shows Back and its title, not the tabs
        for i, view in enumerate(gviews or []):
            if view.get("subview") or (view.get("visible") is False):
                continue
            label = E(view.get("title") or "")
            ic = ctx.icon(None, view["icon"]) if view.get("icon") else ""
            # Like HA: a tab with an icon shows its title only with show_icon_and_title.
            # Icons that aren't bundled look all the same here, so those keep their title.
            bundled = str(view.get("icon") or "").split(":", 1)[-1] in ctx.d.mdi
            cls = "tab sel" if (gdash == dash and (i == cur or view_path(view, i) == views[cur].get("tab_parent"))) else "tab"
            with_title = view.get("show_icon_and_title") and not ctx.d.opts.get("tab_icons_only")
            if ic and (not label or (bundled and not with_title)):
                tabs.append('<a class="%s tabicon" href="/?d=%s&amp;v=%s" title="%s" aria-label="%s">%s</a>' % (
                    cls, E(gdash), E(view_path(view, i)), label, label, ic))
            else:
                tabs.append('<a class="%s" href="/?d=%s&amp;v=%s">%s<span>%s</span></a>' % (
                    cls, E(gdash), E(view_path(view, i)), ic, label))
    if len(tabs) < 2:
        tabs = []
    back = ""
    view = views[cur] if views else {}
    if view.get("subview"):
        bp = view.get("back_path")
        href = nav_href(ctx, bp) if bp else "/?d=%s" % dash
        back = '<a class="tab back" href="%s">%s<span>%s</span></a><span class="vtitle">%s</span>' % (
            E(href), ctx.icon(None, "mdi:arrow-left"), E(ctx.t("back")), E(view.get("title") or ""))
    if not tabs and not back:
        return ""
    return draw_shapes('<nav class="tabs" data-home="%s">%s%s</nav>' % (E(home), back, "".join(tabs)))
