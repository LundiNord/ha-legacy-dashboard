"""Names on cards. Home Assistant can store a name as parts, such as
[{"type": "area"}, {"type": "text", "text": "x"}], and tiles once showed an error for those.
"""
import html

import pytest

import render
from conftest import text_of

PARTS = [{"type": "area"}, {"type": "text", "text": "&"}, {"type": "device"}]
ENTITIES = ["sensor.outdoor_temperature", "light.kitchen", "media_player.kitchen_speaker"]


@pytest.fixture(autouse=True)
def rooms(hass):
    """Put the test entities in a device called Station, in the Lounge on the Ground floor."""
    for eid in ENTITIES:
        hass.registry[eid] = {"entity_id": eid, "device_id": "d1", "area_id": "lounge", "original_name": "Temperature"}
    hass.devices = {"d1": {"id": "d1", "name": "Station", "name_by_user": None}}
    hass.area_names["lounge"] = "Lounge"
    hass.floor_names = {"lounge": "Ground floor"}


@pytest.mark.parametrize("name, shown", [
    (None, "Outdoor temperature"),
    ("My name", "My name"),
    ({"type": "entity"}, "Temperature"),
    ({"type": "device"}, "Station"),
    ({"type": "area"}, "Lounge"),
    ([{"type": "floor"}, {"type": "entity"}], "Ground floor Temperature"),
    (PARTS, "Lounge & Station"),
    ([], "Outdoor temperature"),
])
def test_tile_name(card, name, shown):
    cfg = {"type": "tile", "entity": "sensor.outdoor_temperature", "name": name}
    assert html.unescape(text_of(card(cfg))).startswith(shown + " 13.8")


def test_entity_without_its_own_name_uses_the_device(card, hass):
    hass.registry["sensor.outdoor_temperature"]["original_name"] = None
    assert "Station" in text_of(card({"type": "tile", "entity": "sensor.outdoor_temperature", "name": {"type": "entity"}}))


@pytest.mark.parametrize("kind", sorted(render.CARDS))
@pytest.mark.parametrize("eid", ENTITIES)
def test_every_card_accepts_a_name_in_parts(card, kind, eid):
    if kind == "statistic" and not eid.startswith("sensor."):
        pytest.skip("only sensors have statistics")
    row = {"entity": eid, "name": PARTS}
    # Each card picks what it knows: the entity itself, a list of them, or another card.
    cfg = dict(row, type=kind, card=dict(row, type="tile"), url="https://example.com",
               images=["/local/a.png"])
    cfg.update({k: [row] for k in ("entities", "players", "buttons", "chips", "badges")})
    assert "{'type'" not in html.unescape(card(cfg))


@pytest.mark.parametrize("kind", ["history-graph", "statistics-graph"])
def test_graph_uses_the_name_set_in_the_card(card, kind):
    shown = text_of(card({"type": kind, "entities": [
        {"entity": "sensor.outdoor_temperature", "name": "My name"}, "sensor.living_room_temperature"]}))
    assert "My name" in shown and "Outdoor temperature" not in shown
    assert "Living room temperature" in shown
