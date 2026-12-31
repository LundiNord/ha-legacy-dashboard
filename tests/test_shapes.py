"""Coloured circles and squares that iOS 12 has no emoji for: the app draws them."""
import pytest

import render

GREEN, YELLOW, BLUE_SQUARE = "\U0001F7E2", "\U0001F7E1", "\U0001F7E6"


def view(hass, *cards):
    ctx = render.Ctx(hass, "demo", "0")
    return "".join(render.render_view(ctx, {"cards": list(cards)}, "0")[1].values())


@pytest.mark.parametrize("shape, look", [(GREEN, "shape round"), (YELLOW, "shape round"), (BLUE_SQUARE, "shape")])
def test_drawn_in_a_markdown_card(hass, shape, look):
    out = view(hass, {"type": "markdown", "content": "Wohnzimmer " + shape})
    assert 'Wohnzimmer <span class="%s"' % look in out
    assert ">%s<" % shape not in out and " %s<" % shape not in out


def test_drawn_in_names_and_nested_cards(hass):
    tile = {"type": "tile", "entity": "light.kitchen", "name": GREEN + " Kitchen"}
    assert view(hass, {"type": "vertical-stack", "cards": [tile, tile]}).count("shape round") == 2


def test_older_emoji_stay_text(hass):
    out = view(hass, {"type": "markdown", "content": "\U0001F534 \u26AB"})
    assert "\U0001F534 \u26AB" in out and "shape" not in out


def test_attributes_and_svg_stay_as_they_are():
    out = '<a title="a > %s" data-x=\'%s\'>x</a><svg><text>%s</text></svg>' % (GREEN, GREEN, GREEN)
    assert render.draw_shapes(out) == out


def test_drawn_in_tabs(hass):
    ctx = render.Ctx(hass, "demo", "0")
    assert "shape round" in render.render_tabs(ctx, "demo", [{"title": GREEN + " One"}, {"title": "Two"}], 0)
