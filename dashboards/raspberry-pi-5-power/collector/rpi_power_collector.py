#!/usr/bin/env python3
"""Raspberry Pi 5 power consumption collector.

Reads the current/voltage of every on-board power rail from
`vcgencmd pmic_read_adc`, computes watts per rail and writes them to InfluxDB.

Note: the PMIC only measures the rails on the board itself. Power drawn by USB
devices, by an NVMe drive on an M.2 HAT, and regulator losses are NOT included
in this total; real wall consumption is typically ~1.2-1.4x the value reported
here.
"""

import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INFLUX_URL = os.environ.get("INFLUX_URL", "http://127.0.0.1:8086")
INFLUX_DB = os.environ.get("INFLUX_DB", "rpi_power")
INTERVAL = float(os.environ.get("INTERVAL", "10"))
HOST = os.environ.get("HOSTNAME_TAG", socket.gethostname())
# JSON endpoint that Home Assistant REST sensors can scrape
HTTP_PORT = int(os.environ.get("HTTP_PORT", "9101"))

ADC_LINE = re.compile(r"^\s*(\w+)_([AV])\s+(?:current|volt)\(\d+\)=([\d.]+)A?V?\s*$")

# The five physical power domains on the board -> which rails belong to each
DOMAINS = {
    "soc_core": ["VDD_CORE"],
    "memory": ["DDR_VDD2", "DDR_VDDQ", "1V1_SYS"],
    "io_periph": ["3V3_SYS", "1V8_SYS", "0V8_SW", "0V8_AON", "3V3_DAC", "3V3_ADC"],
    "wifi_bt": ["3V7_WL_SW"],
    "hdmi": ["HDMI"],
}

# get_throttled bit -> meaning
THROTTLE_BITS = {
    0: "undervoltage_now",
    1: "arm_freq_capped_now",
    2: "throttled_now",
    3: "soft_temp_limit_now",
    16: "undervoltage_since_boot",
    17: "arm_freq_capped_since_boot",
    18: "throttled_since_boot",
    19: "soft_temp_limit_since_boot",
}


def vcgencmd(*args):
    return subprocess.run(
        ["vcgencmd", *args], capture_output=True, text=True, timeout=10, check=True
    ).stdout


def read_rails():
    """{'VDD_CORE': {'A': 3.29, 'V': 0.858}, ...}"""
    rails = {}
    for line in vcgencmd("pmic_read_adc").splitlines():
        m = ADC_LINE.match(line)
        if m:
            name, kind, value = m.group(1), m.group(2), float(m.group(3))
            rails.setdefault(name, {})[kind] = value
    return rails


def read_throttled():
    raw = vcgencmd("get_throttled").strip()  # throttled=0x0
    return int(raw.split("=")[1], 16)


def collect():
    rails = read_rails()
    if "VDD_CORE" not in rails:
        raise RuntimeError("no PMIC data (vcgencmd pmic_read_adc returned nothing)")

    fields = {}
    rail_watts = {}
    for name, vals in rails.items():
        if "A" in vals and "V" in vals:
            watts = vals["A"] * vals["V"]
            rail_watts[name] = watts
            fields[f"rail_{name}_w"] = watts
            fields[f"rail_{name}_a"] = vals["A"]
        if "V" in vals:
            fields[f"rail_{name}_v"] = vals["V"]

    fields["total_w"] = sum(rail_watts.values())
    for domain, members in DOMAINS.items():
        fields[f"domain_{domain}_w"] = sum(rail_watts.get(r, 0.0) for r in members)

    # Current on the 5V input corresponding to this power (excludes regulator losses)
    ext5v = rails.get("EXT5V", {}).get("V")
    if ext5v:
        fields["input_5v_a"] = fields["total_w"] / ext5v

    fields["cpu_temp_c"] = float(
        re.search(r"([\d.]+)", vcgencmd("measure_temp")).group(1)
    )
    fields["cpu_freq_mhz"] = int(vcgencmd("measure_clock", "arm").split("=")[1]) / 1e6

    throttled = read_throttled()
    fields["throttled_raw"] = float(throttled)
    for bit, label in THROTTLE_BITS.items():
        fields[label] = 1.0 if throttled & (1 << bit) else 0.0

    return fields


def line_protocol(fields):
    body = ",".join(f"{k}={v:.6f}" for k, v in fields.items())
    return f"rpi_power,host={HOST} {body} {time.time_ns()}"


def write(line):
    req = urllib.request.Request(
        f"{INFLUX_URL}/write?" + urllib.parse.urlencode({"db": INFLUX_DB}),
        data=line.encode(),
        method="POST",
    )
    urllib.request.urlopen(req, timeout=10).read()


# --- JSON endpoint for Home Assistant --------------------------------------
# The last reading is kept in memory; an HTTP request does not re-trigger vcgencmd.
_latest = {"data": None, "ts": 0.0}
_latest_lock = threading.Lock()


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.rstrip("/") not in ("", "/metrics.json"):
            self.send_error(404)
            return
        with _latest_lock:
            fields, ts = _latest["data"], _latest["ts"]
        if fields is None:
            self.send_error(503, "no measurement yet")
            return
        payload = json.dumps(
            {**fields, "age_s": round(time.time() - ts, 1), "host": HOST}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # suppress access logs
        pass


def serve_http():
    ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), MetricsHandler).serve_forever()


def main():
    if "--once" in sys.argv:
        f = collect()
        print(f"total={f['total_w']:.2f}W temp={f['cpu_temp_c']}C")
        for k, v in sorted(f.items()):
            if k.startswith(("domain_", "rail_")) and k.endswith("_w"):
                print(f"  {k:32s} {v:6.3f} W")
        write(line_protocol(f))
        print("-> written to InfluxDB")
        return

    threading.Thread(target=serve_http, daemon=True).start()
    print(f"JSON endpoint: http://0.0.0.0:{HTTP_PORT}/metrics.json", flush=True)

    while True:
        started = time.monotonic()
        try:
            fields = collect()
            with _latest_lock:
                _latest["data"], _latest["ts"] = fields, time.time()
            write(line_protocol(fields))
        except Exception as exc:  # a single error must not kill the loop
            print(f"error: {exc}", file=sys.stderr, flush=True)
        time.sleep(max(0.0, INTERVAL - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
