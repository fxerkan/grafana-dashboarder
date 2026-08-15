#!/usr/bin/env python3
"""Create one Home Assistant `ping` config entry per camera, named readably.

Why this exists at all is in README.md next to this file: the `generic` camera platform
is stateless, so ICMP is the only availability signal a dashboard can measure.

    export HA_URL=http://localhost:8123
    export HA_TOKEN=...            # Profile -> Security -> Long-lived access tokens
    python3 setup-ping.py

Idempotent: hosts that already have a ping entry are skipped, so re-run it after adding a
camera. Standard library only - these things run on Raspberry Pis.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

# Edit this. `slug` becomes part of the entity ID and therefore of the InfluxDB
# measurement name, so keep it lowercase and free of spaces.
CAMERAS = [
    {"slug": "hol", "label": "Kamera Hol", "host": "192.0.2.79"},
    {"slug": "salon", "label": "Kamera Salon", "host": "192.0.2.118"},
    {"slug": "ofis", "label": "Kamera Ofis", "host": "192.0.2.147"},
    {"slug": "bahce", "label": "Kamera Bahce", "host": "192.0.2.149"},
    {"slug": "balkon", "label": "Kamera Balkon", "host": "192.0.2.154"},
]

# The dashboard queries these names. Change both together or not at all.
AVAILABILITY_ID = "binary_sensor.kamera_{slug}_cevrimici"
LATENCY_ID = "sensor.kamera_{slug}_gecikme"

HA_URL = os.environ.get("HA_URL", "http://localhost:8123").rstrip("/")
HA_TOKEN = os.environ.get("HA_TOKEN", "")


def rest(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        HA_URL + path, data=data, method=method,
        headers={"Authorization": "Bearer " + HA_TOKEN,
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read() or "null")
    except urllib.error.HTTPError as exc:
        return {"error": exc.code, "body": exc.read().decode()[:400]}


class Websocket:
    """The entity registry is only reachable over the WebSocket API."""

    def __init__(self):
        try:
            import websocket  # websocket-client
        except ImportError:
            sys.exit("The entity-registry half needs websocket-client:\n"
                     "  pip install websocket-client\n"
                     "Or rename the entities by hand in the Home Assistant UI - the "
                     "config entries created above are already correct.")
        self.ws = websocket.create_connection(
            HA_URL.replace("http", "ws", 1) + "/api/websocket", timeout=60)
        self.id = 0
        json.loads(self.ws.recv())  # auth_required
        self.ws.send(json.dumps({"type": "auth", "access_token": HA_TOKEN}))
        if json.loads(self.ws.recv())["type"] != "auth_ok":
            sys.exit("Home Assistant rejected the token")

    def cmd(self, type_, **kw):
        self.id += 1
        self.ws.send(json.dumps({"id": self.id, "type": type_, **kw}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.id and msg["type"] == "result":
                return msg.get("result") if msg["success"] else {"error": msg.get("error")}


def main():
    if not HA_TOKEN:
        sys.exit("Set HA_TOKEN to a long-lived access token")

    entries = rest("GET", "/api/config/config_entries/entry")
    if isinstance(entries, dict) and "error" in entries:
        sys.exit(f"Could not list config entries: {entries}")
    existing = {e["title"] for e in entries if e["domain"] == "ping"}

    created = []
    for cam in CAMERAS:
        if cam["host"] in existing:
            print(f"skip    {cam['label']} ({cam['host']}) - already configured")
            continue
        flow = rest("POST", "/api/config/config_entries/flow",
                    {"handler": "ping", "show_advanced_options": True})
        if "error" in flow:
            sys.exit(f"Could not start a ping config flow: {flow}")
        result = rest("POST", f"/api/config/config_entries/flow/{flow['flow_id']}",
                      {"host": cam["host"]})
        if result.get("type") != "create_entry":
            print(f"FAILED  {cam['label']} ({cam['host']}): {result}")
            continue
        print(f"created {cam['label']} ({cam['host']})")
        created.append(cam)

    if not created:
        print("Nothing to rename.")
        return

    # Ping needs a moment to register its entities before they can be renamed.
    time.sleep(5)
    ws = Websocket()
    registry = ws.cmd("config/entity_registry/list")
    by_host = {c["host"].replace(".", "_"): c for c in CAMERAS}

    for ent in registry:
        if ent.get("platform") != "ping":
            continue
        eid = ent["entity_id"]
        domain, obj = eid.split(".", 1)
        cam = next((c for key, c in by_host.items() if key in obj), None)
        if not cam:
            continue
        if domain == "binary_sensor":
            new_id = AVAILABILITY_ID.format(slug=cam["slug"])
            new_name = f"{cam['label']} Online"
        elif domain == "sensor" and obj.endswith("round_trip_time_average"):
            new_id = LATENCY_ID.format(slug=cam["slug"])
            new_name = f"{cam['label']} Latency"
        else:
            # The minimum/maximum/jitter sensors and the device_tracker stay as they are.
            continue
        res = ws.cmd("config/entity_registry/update", entity_id=eid,
                     new_entity_id=new_id, name=new_name, disabled_by=None)
        print(f"rename  {eid} -> {new_id}"
              + (f"  FAILED: {res['error']}" if isinstance(res, dict) and "error" in res
                 else ""))

    # A rename only takes effect on the live entity after the entry is reloaded.
    for entry in rest("GET", "/api/config/config_entries/entry"):
        if entry["domain"] == "ping":
            rest("POST", f"/api/config/config_entries/entry/{entry['entry_id']}/reload")
    print("\nReloaded. Add the new entities to your influxdb: include filter next - "
          "see README.md.")


if __name__ == "__main__":
    main()
