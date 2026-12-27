"""Every page of the demo dashboard, which has every card the app supports."""
import asyncio

import demo_data
import pytest


@pytest.mark.parametrize("path", [v["path"] for v in demo_data.DASHBOARD["views"]])
def test_no_card_shows_an_error(hass, path):
    page = asyncio.run(hass.render("demo", path))
    assert page["cards"]
    assert [html for html in page["cards"].values() if "card note" in html] == []
