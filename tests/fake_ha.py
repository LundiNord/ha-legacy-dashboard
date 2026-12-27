"""A stand-in for Home Assistant's websocket API, with the demo's states and a small dashboard.

    python tests/fake_ha.py <port>
"""
import json
import sys
from pathlib import Path

from aiohttp import WSMsgType, web

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("tools/demo", "legacy_dashboard/app")]
import demo_data as D  # noqa: E402

DASHBOARD = {"title": "Home", "views": [
    {"title": "First", "path": "first", "icon": "mdi:home", "cards": [
        {"type": "tile", "entity": "light.kitchen"},
        {"type": "media-control", "entity": "media_player.kitchen_speaker"}]},
    {"title": "Second", "path": "second", "icon": "mdi:music", "show_icon_and_title": True, "cards": [
        {"type": "tile", "entity": "sensor.outdoor_temperature"}]},
    {"title": "Third", "path": "third", "cards": [{"type": "markdown", "content": "Hello"}]},
]}


def answer(msg):
    kind = msg["type"]
    if kind == "get_config":
        return {"time_zone": "Europe/Berlin", "currency": "EUR"}
    if kind == "get_states":
        return [{"entity_id": e, "state": s["state"], "attributes": s["attributes"], "last_changed": s["lc"],
                 "last_updated": s["lu"]} for e, s in D.STATES.items()]
    if kind == "lovelace/config":
        return DASHBOARD
    if kind.startswith("config/"):
        return []
    return {}


async def websocket(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    await ws.send_json({"type": "auth_required"})
    await ws.receive_json()
    await ws.send_json({"type": "auth_ok", "ha_version": "test"})
    async for m in ws:
        if m.type == WSMsgType.TEXT:
            msg = json.loads(m.data)
            await ws.send_json({"id": msg["id"], "type": "result", "success": True, "result": answer(msg)})
    return ws


async def ready(request):
    return web.Response(text="ready")


if __name__ == "__main__":
    app = web.Application()
    app.router.add_get("/", ready)
    app.router.add_get("/ws", websocket)
    web.run_app(app, host="127.0.0.1", port=int(sys.argv[1]), print=None)
