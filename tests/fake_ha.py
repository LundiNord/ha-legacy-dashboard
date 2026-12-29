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
    {"title": "Live", "path": "live", "subview": True, "sections": [
        {"cards": [{"type": "markdown", "content": "{{ now() }}"}]},
        {"cards": [{"type": "tile", "entity": "light.garden", "name": "Only while on"}],
         "visibility": [{"condition": "state", "entity": "light.garden", "state": "on"}]}]},
]}

DASHBOARD["views"].append({"title": "Volume", "path": "volume", "subview": True, "cards": [
    {"type": "custom:maxi-media-player", "entities": ["media_player.kitchen_speaker"]}]})

# lovelace/config fails for anything else, with Home Assistant's "unknown config".
KNOWN_DASHBOARDS = {"home", "dashboard-kitchen", "lovelace"}

connections = set()
calls = []  # the services that the app called
subscriptions = {}  # event type -> (connection, id)
templates = 0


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
    if kind == "lovelace/dashboards/list":
        return [{"url_path": "home", "title": "Home", "mode": "storage"},
                {"url_path": "dashboard-kitchen", "title": "Kitchen", "mode": "storage"}]
    return {}


async def websocket(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    await ws.send_json({"type": "auth_required"})
    await ws.receive_json()
    await ws.send_json({"type": "auth_ok", "ha_version": "test"})
    connections.add(ws)
    async for m in ws:
        if m.type == WSMsgType.TEXT:
            msg = json.loads(m.data)
            if msg["type"] == "lovelace/config" and msg.get("url_path") not in KNOWN_DASHBOARDS:
                await ws.send_json({"id": msg["id"], "type": "result", "success": False,
                                    "error": {"code": "unknown_error", "message": "unknown config"}})
                continue
            if msg["type"] == "call_service":
                calls.append(msg)
            await ws.send_json({"id": msg["id"], "type": "result", "success": True, "result": answer(msg)})
            if msg["type"] == "subscribe_events":
                subscriptions[msg["event_type"]] = (ws, msg["id"])
            if msg["type"] == "render_template":
                global templates
                templates += 1
                await ws.send_json({"id": msg["id"], "type": "event", "event": {"result": "Rendered %d times" % templates}})
    connections.discard(ws)
    return ws


async def disconnect(request):
    """Drop every connection, as a restart of Home Assistant does."""
    for ws in list(connections):
        await ws.close()
    return web.Response(text="done")


async def change(request):
    """/change?entity=light.garden&state=on"""
    eid, state = request.query["entity"], request.query["state"]
    D.STATES[eid]["state"] = state
    ws, mid = subscriptions["state_changed"]
    await ws.send_json({"id": mid, "type": "event", "event": {"data": {"entity_id": eid, "new_state": {
        "state": state, "attributes": D.STATES[eid]["attributes"]}}}})
    return web.Response(text="done")


async def called(request):
    return web.json_response(calls)


async def ready(request):
    return web.Response(text="ready")


if __name__ == "__main__":
    app = web.Application()
    app.router.add_get("/", ready)
    app.router.add_get("/calls", called)
    app.router.add_get("/ws", websocket)
    app.router.add_get("/disconnect", disconnect)
    app.router.add_get("/change", change)
    web.run_app(app, host="127.0.0.1", port=int(sys.argv[1]), print=None)
