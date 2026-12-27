"""What only shows in a browser: tabs that change by themselves, and the shape of the buttons.

The browser's clock is moved forward by hand, so waiting a minute takes no time.
"""
import os

import pytest
from playwright.sync_api import sync_playwright


@pytest.fixture(scope="module")
def browser():
    # GitHub's machines have Chrome. Elsewhere, CHROME can name the program to use.
    path = os.environ.get("CHROME")
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=path) if path else p.chromium.launch(channel="chrome")
        yield b
        b.close()


@pytest.fixture
def ipad(browser):
    context = browser.new_context(viewport={"width": 1024, "height": 768}, has_touch=True)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.clock.install()
    yield page
    context.close()
    assert not errors


def wait(page, seconds):
    page.clock.run_for(seconds * 1000)
    page.wait_for_timeout(300)  # the page asks the server before it leaves


def tab(page):
    page.wait_for_load_state()
    return page.locator("body").get_attribute("data-v")


def test_auto_switch_goes_through_the_tabs(serve, ipad):
    ipad.goto(serve(auto_switch=10) + "/")
    seen = [tab(ipad)]
    for _ in range(3):
        wait(ipad, 11)
        seen.append(tab(ipad))
    assert seen == ["first", "second", "third", "first"]


def test_auto_switch_pauses_after_a_touch(serve, ipad):
    ipad.goto(serve(auto_switch=10) + "/")
    wait(ipad, 5)
    ipad.touchscreen.tap(900, 700)
    wait(ipad, 50)
    assert tab(ipad) == "first"
    wait(ipad, 15)
    assert tab(ipad) == "second"


def test_return_to_first_tab(serve, ipad):
    ipad.goto(serve(return_to_first_tab=30) + "/?d=home&v=third")
    wait(ipad, 20)
    ipad.touchscreen.tap(900, 700)
    wait(ipad, 20)
    assert tab(ipad) == "third"
    wait(ipad, 15)
    assert tab(ipad) == "first"
    wait(ipad, 60)
    assert tab(ipad) == "first"


def test_tabs_stay_when_both_are_off(serve, ipad):
    ipad.goto(serve() + "/?d=home&v=second")
    wait(ipad, 300)
    assert tab(ipad) == "second"


def test_player_buttons_are_round(serve, ipad):
    """The play button was once squashed, with its icon too low."""
    ipad.goto(serve() + "/")
    buttons = ipad.evaluate("""() => [].map.call(document.querySelectorAll('.mbtns2 button > span'), b => {
        const a = b.getBoundingClientRect(), i = b.querySelector('.ic').getBoundingClientRect();
        return {width: a.width, height: a.height, radius: parseFloat(getComputedStyle(b).borderTopLeftRadius),
                off: Math.abs((a.top + a.bottom) - (i.top + i.bottom)) / 2};
    })""")
    assert len(buttons) >= 3
    for b in buttons:
        assert abs(b["width"] - b["height"]) < 1 and b["radius"] >= b["width"] / 2 - 1 and b["off"] <= 1.5, b
