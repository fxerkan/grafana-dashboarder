# Making camera availability measurable

This dashboard's availability panels do not read the camera entities. They read a `binary_sensor`
per camera produced by Home Assistant's built-in **ping** integration. This file explains why, and
gives you the two ways to set it up.

## Why not the camera entity

Home Assistant's `generic` camera platform is stateless. It holds an RTSP URL and reports `idle`
whether or not anything is on the other end of it — unplug a camera and the entity keeps saying
`idle` indefinitely. There is nothing to measure.

The integrations that *do* track availability (Xiaomi Miot, tapo_control) mark the entity
`unavailable` instead, and **Home Assistant never writes `unavailable` or `unknown` states to
InfluxDB**. An offline camera therefore produces a gap in the data rather than an off value, which
Grafana draws as nothing at all rather than as a red bar.

ICMP is the one signal that survives both problems: `binary_sensor.<host>` genuinely transitions
to `off`, which writes a point, which draws a bar.

It is not a perfect proxy. A camera that answers ping but has a wedged RTSP daemon reads as online.
That failure mode is real and this dashboard cannot see it — the **Ping Latency** chart is the
nearest early warning, because a camera about to fall over usually gets slow first.

## Setting it up in the UI

Settings → Devices & Services → **Add Integration** → **Ping**, then the camera's IP address.
Repeat per camera.

Two things are worth doing afterwards:

1. **Rename the entities.** Ping names them after the IP: `binary_sensor.192_168_1_79`. Six months
   later nobody knows which camera that is, and the measurement name in InfluxDB is that entity ID.
2. **Enable the round-trip-time sensor.** It ships disabled. Settings → Devices & Services → Ping →
   the entity → the gear icon → Enabled.

The dashboard expects `binary_sensor.kamera_<room>_cevrimici` and `sensor.kamera_<room>_gecikme`.
Use whatever naming you like and substitute it in `dashboard.json` and `alerts.json`.

## Setting it up over the API

Faster for five cameras, and repeatable. Requires a long-lived access token.

```bash
export HA_URL=http://localhost:8123
export HA_TOKEN=...            # Profile → Security → Long-lived access tokens
python3 setup-ping.py
```

`setup-ping.py` in this directory creates one ping config entry per host, renames the availability
and latency entities to readable IDs, enables the latency sensor and reloads each entry. It skips
hosts that already have an entry, so it is safe to re-run after adding a camera.

Edit the `CAMERAS` list at the top of the script before running it.

## Then export them to InfluxDB

```yaml
# configuration.yaml
influxdb:
  include:
    entity_globs:
      - binary_sensor.kamera_*_cevrimici
      - sensor.kamera_*_gecikme
      - camera.kamera_*
```

Restart Home Assistant. The availability rows fill in as cameras change state; a camera that has
been up the whole time writes its first point at the restart and then nothing until it drops, which
is exactly why the tiles query with a 30-day lookback and `fill(previous)`. See
[`docs/troubleshooting.md`](../../../docs/troubleshooting.md).

## Polling interval

Ping defaults to one probe every 5 minutes, and an outage shorter than that can pass between two
probes unrecorded. Lower it under the integration's **Configure** option if you need finer
resolution — at the cost of more points in InfluxDB and, on a busy Wi-Fi network, more probes
competing with the video streams you are trying to protect.
