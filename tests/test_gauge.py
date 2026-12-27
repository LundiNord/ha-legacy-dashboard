"""Gauges: the arc must be there, in a colour that an old browser can draw.

A colour that SVG doesn't know draws nothing, so a gauge with Home Assistant's own
colour names once showed an empty arc.
"""
import re

import pytest

import render

HEX = re.compile(r"^#[0-9a-f]{6}$")


@pytest.fixture
def arcs(card, add_sensor):
    """arcs(settings) -> the colours of the coloured arcs, for a sensor at 7 °C."""
    add_sensor("sensor.outside", "7.0", "Outside")

    def draw(**settings):
        html = card(dict({"type": "gauge", "entity": "sensor.outside", "min": -20, "max": 50}, **settings))
        assert "7.0" in html and "Outside" in html
        paths = re.findall(r"<path [^>]*>", html)
        return [re.search(r'stroke="([^"]*)"', p).group(1) for p in paths if "gtrack" not in p]
    return draw


@pytest.mark.parametrize("color, drawn", [
    ("light-blue", "#03a9f4"),                 # names from Home Assistant's theme
    ("info", "#039be5"),
    ("blue-grey", "#607d8b"),
    ("var(--info-color)", "#039be5"),
    ("var(--light-blue-color)", "#03a9f4"),
    ("var(--my-color, #ff0000)", "#ff0000"),   # an unknown variable with a fallback
    ("#4CAF50", "#4caf50"),
    ("rgb(1, 2, 3)", "#010203"),
    ("skyblue", "skyblue"),                    # a plain CSS name, which browsers know
])
def test_segment_colors(arcs, color, drawn):
    assert arcs(segments=[{"from": -20, "color": color}, {"from": 20, "color": "green"}]) == [drawn]


@pytest.mark.parametrize("color", ["var(--unknown)", "no-such-colour", '"><b>', None])
def test_unknown_colors_become_blue(arcs, color):
    assert arcs(segments=[{"from": -20, "color": color}]) == [render.GAUGE_COLORS["normal"]]


@pytest.mark.parametrize("name", sorted(set(render.NAMED_COLORS) | set(render.VAR_COLORS)))
def test_every_theme_color_can_be_drawn(name):
    for value in (name, "var(--%s-color)" % name) if name in render.NAMED_COLORS else ("var(--%s-color)" % name,):
        assert HEX.match(render.gauge_color(value)), value


def test_without_colors(arcs):
    assert arcs() == [render.GAUGE_COLORS["normal"]]


def test_own_color(arcs):
    assert arcs(color="purple") == ["#%02x%02x%02x" % render.NAMED_COLORS["purple"]]


def test_below_the_first_segment(arcs):
    assert arcs(segments=[{"from": 10, "color": "red"}]) == [render.GAUGE_COLORS["normal"]]


def test_severity(arcs):
    assert arcs(severity={"green": 0, "yellow": 20, "red": 30}) == [render.GAUGE_COLORS["green"]]


def test_needle_shows_every_segment(arcs):
    colors = arcs(needle=True, segments=[{"from": -20, "color": "light-blue"}, {"from": 15, "color": "green"},
                                         {"from": 30, "color": "var(--error-color)"}])
    assert len(colors) == 3 and all(HEX.match(c) for c in colors)


def test_needle_without_colors(arcs):
    assert arcs(needle=True) == [render.GAUGE_COLORS["normal"]]


@pytest.mark.parametrize("state", ["unavailable", "unknown"])
def test_sensor_without_a_value(card, add_sensor, state):
    add_sensor("sensor.outside", state, "Outside")
    assert state.capitalize() in card({"type": "gauge", "entity": "sensor.outside"})
