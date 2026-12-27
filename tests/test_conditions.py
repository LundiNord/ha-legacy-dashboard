"""Visibility conditions and the entity-filter card, which must decide as Home Assistant does."""
import asyncio

import pytest

import render
from conftest import text_of

LIGHT = "light.garden"          # off
WARM = "sensor.living_room_temperature"  # 21.4
COOL = "sensor.outdoor_temperature"      # 13.8
ON = {"condition": "state", "entity": LIGHT, "state": "on"}
OFF = {"condition": "state", "entity": LIGHT, "state": "off"}


@pytest.mark.parametrize("condition, shown", [
    (OFF, True), (ON, False),
    ({"entity": LIGHT, "state_not": "on"}, True),
    ({"condition": "state", "entity": LIGHT, "state": ["on", "off"]}, True),
    # Another entity's state as the value to compare with
    ({"condition": "state", "entity": LIGHT, "state": "light.bedroom"}, True),
    ({"condition": "state", "entity": LIGHT, "state": "light.kitchen"}, False),
    ({"condition": "numeric_state", "entity": WARM, "above": 20, "below": "22"}, True),
    ({"condition": "numeric_state", "entity": WARM, "above": COOL}, True),
    ({"condition": "numeric_state", "entity": WARM, "below": COOL}, False),
    ({"condition": "numeric_state", "entity": WARM, "above": None, "below": 22}, True),
    # An attribute instead of the state
    ({"condition": "state", "entity": WARM, "attribute": "device_class", "state": "temperature"}, True),
    ({"condition": "numeric_state", "entity": "light.kitchen", "attribute": "brightness", "above": 100}, True),
    ({"condition": "state", "entity": "light.gone", "state": "unknown"}, True),
    ({"condition": "state", "entity_id": [LIGHT, "light.kitchen"], "state": "off"}, False),
    # not: none of them may be true
    ({"condition": "not", "conditions": [ON]}, True),
    ({"condition": "not", "conditions": [ON, OFF]}, False),
    ({"condition": "or", "conditions": [ON, OFF]}, True),
    ({"condition": "and", "conditions": [ON, OFF]}, False),
])
def test_card_visibility(card, condition, shown):
    out = card({"type": "markdown", "content": "Hello", "visibility": [condition]})
    assert ("Hello" in out) == shown


def test_condition_without_entity_uses_the_cards_own(card):
    tile = {"type": "tile", "entity": LIGHT, "visibility": [{"condition": "state", "state": "on"}]}
    assert card(tile) == ""
    assert card(dict(tile, visibility=[{"condition": "state", "state": "off"}])) != ""


def test_a_broken_card_does_not_break_the_page(hass):
    """A card that can't be drawn becomes a note. It once took the whole page down."""
    cards = [{"type": "markdown", "content": "Fine"},
             {"type": "tile", "entity": LIGHT, "visibility": ["nonsense"]},
             {"type": "custom:unknown", "entities": [{"entity": 5}]}]
    hass.lovelace["demo"] = {"views": [{"cards": cards}]}
    page = asyncio.run(hass.render("demo", ""))
    assert "Fine" in page["layout"]


@pytest.mark.parametrize("settings, kept", [
    ({"state_filter": ["on"]}, ["Kitchen"]),
    ({"state_filter": [{"operator": "==", "value": "off"}]}, ["Garden"]),
    ({"state_filter": [{"operator": "!=", "value": "off"}]}, ["Kitchen"]),
    ({"state_filter": [{"operator": "in", "value": ["on", "home"]}]}, ["Kitchen"]),
    ({"state_filter": [{"operator": "not in", "value": ["on"]}]}, ["Garden"]),
    ({"state_filter": [{"operator": "regex", "value": "^of"}]}, ["Garden"]),
    ({"state_filter": [{"operator": ">", "value": 100, "attribute": "brightness"}]}, ["Kitchen"]),
    ({"conditions": [{"condition": "state", "state": "on"}]}, ["Kitchen"]),
])
def test_entity_filter(card, settings, kept):
    out = text_of(card(dict({"type": "entity-filter", "entities": ["light.kitchen", LIGHT, "light.gone"]}, **settings)))
    assert [n for n in ("Kitchen", "Garden", "light.gone") if n in out] == kept


@pytest.mark.parametrize("operator, value, kept", [("<", 20, "Outdoor"), (">=", "20", "Living room"), ("==", "21.40", "Living room")])
def test_entity_filter_with_numbers(card, operator, value, kept):
    out = text_of(card({"type": "entity-filter", "entities": [WARM, COOL],
                        "state_filter": [{"operator": operator, "value": value}]}))
    assert [n for n in ("Living room", "Outdoor") if n in out] == [kept]
