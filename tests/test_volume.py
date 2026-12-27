"""The volume buttons of media players."""
import pytest

import render

SPEAKER = "media_player.kitchen_speaker"


def steps(hass, cfg):
    ctx = render.Ctx(hass, "demo", "0")
    render.card_html(ctx, cfg)
    return sorted({a["volume_delta"] for a in ctx.actions.values() if a.get("volume_delta")})


@pytest.mark.parametrize("extra, size", [
    ({}, 0.02),
    ({"volumeStepSize": 1}, 0.01),
    ({"volumeStepSize": 1, "player": {"volumeStepSize": 4}}, 0.04),
    ({"volumeStepSize": "x"}, 0.02),
])
def test_maxi_media_player(hass, extra, size):
    assert steps(hass, dict({"type": "custom:maxi-media-player", "entities": [SPEAKER]}, **extra)) == [-size, size]


@pytest.mark.parametrize("extra, size", [({}, 0.02), ({"step": 10}, 0.1)])
def test_tile(hass, extra, size):
    feature = dict({"type": "media-player-volume-buttons"}, **extra)
    assert steps(hass, {"type": "tile", "entity": SPEAKER, "features": [feature]}) == [-size, size]
