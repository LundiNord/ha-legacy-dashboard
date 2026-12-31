"""The setup page: which dashboards exist, so the dashboards option isn't set blind."""
from conftest import get, text_of


def test_setup_lists_every_dashboard(serve):
    page = get(serve(dashboards=["home"]) + "/setup")
    text = text_of(page)
    assert "Kitchen" in text
    assert "dashboard-kitchen" in text
    assert "lovelace" in text  # the default Overview is not in Home Assistant's list
    assert "dashboards:" in page


def test_setup_shows_the_option(serve):
    page = get(serve(dashboards=["home"], language="pt") + "/setup")
    assert "  - home" in page
    assert "language: pt" in page
    assert "Abrir" in page  # a link for the dashboards the app may show


def test_setup_without_any_dashboard(serve):
    # The page can't show a dashboard, so it opens the setup page instead of failing.
    page = get(serve(dashboards=[]) + "/")
    assert "dashboard-kitchen" in text_of(page)


def test_a_missing_dashboard_names_the_others(serve):
    text = text_of(get(serve(dashboards=["nope"]) + "/"))
    assert "nope" in text
    assert "dashboard-kitchen" in text
    assert "See the dashboards" in text  # the link to /setup


def test_setup_keeps_the_language(serve):
    # The app has no German words of its own, but the option still sets the state names.
    assert "language: de" in get(serve(dashboards=["home"], language="de") + "/setup")
