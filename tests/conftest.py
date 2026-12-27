"""Shared pieces of the tests: the demo's made-up home, and the real server with a stand-in Home Assistant."""
import asyncio
import copy
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "legacy_dashboard" / "app"
sys.path[:0] = [str(ROOT / "tools" / "demo"), str(APP)]

import build_demo  # noqa: E402
import render  # noqa: E402


@pytest.fixture
def hass():
    """The demo's home. Each test gets its own copy, so it can change states and names."""
    h = build_demo.DemoHass()
    h.states = copy.deepcopy(h.states)
    return h


@pytest.fixture
def card(hass):
    """card(config) -> the card's HTML, with its history and other data loaded.

    The app shows a small note in place of a card that fails, so a note fails the test."""
    def draw(cfg):
        for _ in range(4):
            ctx = render.Ctx(hass, "demo", "0")
            out = render.card_html(ctx, cfg)
            if not ctx.missing:
                break
            asyncio.run(hass.fetch_missing(ctx.missing))
        assert "card note" not in out, "the card shows an error: " + out
        return out
    return draw


@pytest.fixture
def add_sensor(hass):
    def add(eid, state, name, unit="°C", rows=None):
        """Add a sensor, with rows = [(hours ago, state), ...] as its history of the last day."""
        hass.states[eid] = {"state": str(state), "attributes": {"friendly_name": name, "unit_of_measurement": unit},
                            "lc": None, "lu": None}
        if rows is not None:
            now = time.time()
            key = ("history", (eid,), 24.0)
            hass.data[key] = {eid: [(now - hours * 3600, s) for hours, s in rows]}
            hass.data_time[key] = now
        return eid
    return add


def text_of(html):
    """The words a person sees in some HTML."""
    html = re.sub(r"<svg.*?</svg>", " ", html, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return r.read().decode()


def wait_for(check, what, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(0.1)
    raise AssertionError("%s didn't start within %d seconds" % (what, seconds))


@pytest.fixture(scope="session")
def home_assistant():
    """A stand-in for Home Assistant (fake_ha.py) that the server connects to. Gives its port."""
    port = free_port()
    proc = subprocess.Popen([sys.executable, str(Path(__file__).with_name("fake_ha.py")), str(port)])
    try:
        wait_for(lambda: get("http://127.0.0.1:%d/" % port), "the stand-in Home Assistant")
        yield port
    finally:
        proc.kill()
        proc.wait()


@pytest.fixture
def serve(home_assistant, tmp_path):
    """serve(option=value, ...) starts the app with these settings and gives its address."""
    procs = []

    def start(**options):
        port = free_port()
        file = tmp_path / ("options-%d.json" % port)
        file.write_text(json.dumps(dict({"dashboards": ["home"]}, **options)))
        env = {k: v for k, v in os.environ.items() if k not in ("DASHBOARDS", "SUPERVISOR_TOKEN", "CORE_DIRECT")}
        core = "127.0.0.1:%d" % home_assistant
        env.update(OPTIONS_FILE=str(file), PORT=str(port), HA_TOKEN="test", CORE_WS="ws://%s/ws" % core,
                   CORE_HTTP="http://" + core)
        procs.append(subprocess.Popen([sys.executable, str(APP / "server.py")], env=env))
        url = "http://127.0.0.1:%d" % port
        wait_for(lambda: json.loads(get(url + "/rev"))["ok"], "the app")
        return url

    yield start
    for p in procs:
        p.kill()
        p.wait()
