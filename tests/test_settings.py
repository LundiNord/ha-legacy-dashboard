"""The app's settings: how config.yaml describes them, and what each one changes in the served page."""
import re

import pytest
import yaml

import server
from conftest import ROOT, get

CONFIG = yaml.safe_load((ROOT / "legacy_dashboard" / "config.yaml").read_text())


@pytest.mark.parametrize("lang", ["en", "de"])
def test_every_setting_is_explained(lang):
    texts = yaml.safe_load((ROOT / "legacy_dashboard" / "translations" / (lang + ".yaml")).read_text())["configuration"]
    assert set(texts) == set(CONFIG["schema"])
    assert all(t.get("name") and t.get("description") for t in texts.values())


def test_defaults_match_the_server(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "OPTIONS_FILE", tmp_path / "missing.json")
    monkeypatch.delenv("DASHBOARDS", raising=False)
    assert server.load_options() == CONFIG["options"]
    assert set(CONFIG["options"]) == set(CONFIG["schema"])


@pytest.mark.parametrize("read, name, cases", [
    (server.text_size, "text_size", {None: 120, "": 120, "big": 120, 100: 100, "140": 140, 10: 80, 500: 160}),
    (server.auto_switch, "auto_switch", {None: 0, "x": 0, 0: 0, -5: 0, 1: 5, 30: 30, 9999: 3600}),
    (server.return_to_first_tab, "return_to_first_tab", {None: 0, "x": 0, 0: 0, -5: 0, 1: 10, 60: 60, 9999: 3600}),
])
def test_numbers_stay_in_range(read, name, cases):
    assert read({}) == cases[None]
    assert {value: read({name: value}) for value in cases} == cases


@pytest.mark.parametrize("appearance, day, night", [
    ("dark", "dark", "dark"), ("light", "light", "light"), ("sun", "light", "dark")])
def test_dark_or_bright(hass, appearance, day, night):
    hass.opts["appearance"] = appearance
    looks = []
    for sun in ("above_horizon", "below_horizon"):
        hass.states["sun.sun"]["state"] = sun
        looks.append(hass.appearance(None))
    assert looks == [day, night]


@pytest.mark.parametrize("background, look", [("#ffffff", "light"), ("#111111", "dark"), (None, "dark")])
def test_auto_follows_the_theme(hass, background, look):
    hass.themes = {"mine": {"primary-background-color": background}}
    assert hass.appearance({"theme": "mine"}) == look


def tab_titles(page):
    """The tabs as they look: the title, or None for a tab with only an icon."""
    nav = re.search(r"<nav.*?</nav>", page, re.S).group(0)
    return [(re.search(r"<span>(.*?)</span>", a) or [None, None])[1] for a in re.findall(r"<a .*?</a>", nav, re.S)]


def css_sizes(url, page):
    css = get(url + re.search(r'href="(/static/style\.css[^"]*)"', page).group(1))
    return re.findall(r"font-size: ([\d.]+)px", css)


def test_page_with_default_settings(serve):
    url = serve()
    page = get(url + "/")
    assert 'class="theme-dark"' in page
    assert 'data-switch="0"' in page and 'data-return="0"' in page
    assert tab_titles(page) == [None, "Second", "Third"]  # as set in each view
    original = re.findall(r"font-size: (\d+)px", (server.APP_DIR / "static" / "style.css").read_text())
    assert css_sizes(url, page) == [n if int(n) > 30 else "%g" % round(int(n) * 1.2, 1) for n in original]


def test_page_with_changed_settings(serve):
    url = serve(dashboards=["home", "energy"], tab_dashboards=["home", "energy"], appearance="light", text_size=100,
                auto_switch=30, return_to_first_tab=60, tab_icons_only=True)
    page = get(url + "/?d=home&v=second")
    assert 'class="theme-light"' in page
    assert 'data-switch="30"' in page and 'data-return="60"' in page
    assert 'data-home="/?d=home&amp;v=first"' in page
    # Only icons, except for a page that has none; the Energy page joins the same tab bar.
    assert tab_titles(page)[:3] == [None, None, "Third"]
    assert "d=energy" in re.search(r"<nav.*?</nav>", page, re.S).group(0)
    original = re.findall(r"font-size: (\d+)px", (server.APP_DIR / "static" / "style.css").read_text())
    assert css_sizes(url, page) == original
