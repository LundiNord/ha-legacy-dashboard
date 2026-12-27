"""Single cards with values that Home Assistant really sends, but that once went wrong."""
from datetime import timedelta

import pytest

import render
from conftest import text_of


@pytest.mark.parametrize("cfg", [
    {"type": "tile", "entity": "light.kitchen", "name": 2026},
    {"type": "entities", "entities": ["light.kitchen"], "title": 2026},
    {"type": "heading", "heading": 2026},
    {"type": "markdown", "content": 2026},
    {"type": "energy-usage-graph", "title": 2026},
])
def test_a_number_as_text(card, cfg):
    assert "2026" in card(cfg)


def test_empty_fields_count_as_missing(card):
    assert "13.8" in card({"type": "gauge", "entity": "sensor.outdoor_temperature", "min": None, "max": None})
    assert card({"type": "heading", "heading": None}) and card({"type": "markdown", "content": None})


def climate(hass):
    return next(e for e in hass.states if e.startswith("climate."))


def test_thermostat_without_a_thermometer(card, hass):
    eid = climate(hass)
    hass.states[eid]["attributes"]["current_temperature"] = None
    assert "None" not in card({"type": "thermostat", "entity": eid})


def test_thermostat_buttons_add_up_and_stay_in_range(card, hass):
    """+ and - carry a step, so quick taps add up, and the thermostat's own limits."""
    eid = climate(hass)
    hass.states[eid]["attributes"].update(temperature=21, target_temp_step=0.5, min_temp=7, max_temp=30)
    ctx = render.Ctx(hass, "demo", "0")
    render.card_html(ctx, {"type": "thermostat", "entity": eid})
    steps = sorted((a["delta"]["step"], a["delta"]["min"], a["delta"]["max"]) for a in ctx.actions.values())
    assert steps == [(-0.5, 7, 30), (0.5, 7, 30)]


def test_weather_without_a_temperature(card, hass):
    hass.states["weather.home"]["attributes"]["temperature"] = None
    hass.forecasts[("weather.home", "daily")] = [{"datetime": "2026-12-27T11:00:00+00:00", "condition": "sunny",
                                                 "temperature": None}]
    assert "None" not in card({"type": "weather-forecast", "entity": "weather.home"})


def test_battery_badge_with_a_broken_value(card, hass):
    hass.states["sensor.tablet_battery"]["state"] = "nan"
    assert "Kitchen tablet" in card({"type": "tile", "entity": "sensor.tablet_battery"})


@pytest.fixture
def calendar(card, hass):
    """calendar(start, end) -> the card's text, for one event at these distances from now."""
    def draw(start, end):
        now = render.Ctx(hass, "demo", "0").now
        key = ("calendar", ("calendar.family",), 14)
        hass.data[key] = [{"calendar": "calendar.family", "summary": "Party", "start": {"dateTime": (now + start).isoformat()},
                           "end": {"dateTime": (now + end).isoformat()}}]
        hass.data_time[key] = now.timestamp()
        return text_of(card({"type": "calendar", "entities": ["calendar.family"]}))
    return draw


def test_calendar_shows_an_event_that_started_yesterday(calendar):
    assert "Party" in calendar(timedelta(days=-1), timedelta(seconds=30))
    assert "Party" not in calendar(timedelta(days=-2), timedelta(days=-1))


UPLOADED = {"media_content_id": "media-source://image_upload/abc123", "media_content_type": "image/png"}


@pytest.mark.parametrize("cfg, path", [
    ({"type": "picture", "image": "/local/a.png"}, "/local/a.png"),
    ({"type": "picture", "image": UPLOADED}, "/api/image/serve/abc123/original"),
    ({"type": "picture-elements", "image": UPLOADED, "elements": []}, "/api/image/serve/abc123/original"),
    ({"type": "picture", "image_entity": "person.alex"}, "/api/alex.png"),
])
def test_pictures(hass, cfg, path):
    hass.states["person.alex"]["attributes"]["entity_picture"] = "/api/alex.png"
    ctx = render.Ctx(hass, "demo", "0")
    assert "card note" not in render.card_html(ctx, cfg)
    assert list(ctx.images.values()) == [path]
