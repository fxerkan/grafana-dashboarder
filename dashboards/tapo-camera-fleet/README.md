# Camera Fleet (Tapo + Xiaomi)

Eight cameras, one question: which of them is actually recording right now. Availability comes from
ICMP rather than from the camera entities, because Home Assistant's `generic` camera platform is
stateless — it cheerfully reports `idle` for a camera that has been unplugged for a week.

Latency is on here for a reason as well. A camera whose round-trip time is climbing is one whose
RTSP stream is about to start stuttering, and it usually does so a day or two before it drops off
entirely.

| | |
|---|---|
| **Dashboard UID** | `tapo-cams` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `binary_sensor.kamera_*_cevrimici` and others |
| **Default range** | last 24 hours, refresh 30s |
| **Grafana folder** | Tapo (`gd-tapo`) |
| **Alerts** | 5 rules in `alerts.json` |

## Panels

| Panel | What it tells you |
|---|---|
| Hol | Whether the Hol camera answers a ping, and how long it takes |
| Salon | Whether the Salon camera answers a ping, and how long it takes |
| Ofis | Whether the Ofis camera answers a ping, and how long it takes |
| Bahçe | Whether the Bahçe camera answers a ping, and how long it takes |
| Balkon | Whether the Balkon camera answers a ping, and how long it takes |
| Fleet | How many of the five cameras are answering right now |
| Availability | Uptime for each camera over the window |
| Ping Latency | Round-trip time to each camera |
| **Streaming and Other Cameras** | *row* |
| RTSP Stream Activity | What Home Assistant thinks each camera entity is doing |
| Xiaomi Cameras | The three Xiaomi chuangmi.camera.046c04 units, which come through the Xiaomi Miot Auto integration rather than RTSP |

## Install

### 1. Home Assistant → cameras

The five Tapo units are added as `generic` cameras over RTSP:

```yaml
# configuration.yaml
camera:
  - platform: generic
    name: Kamera Salon
    stream_source: rtsp://<user>:<password>@192.0.2.118:554/stream1
```

Use the camera account you created in the Tapo app under **Advanced → Camera Account**, not your
TP-Link cloud login. Port 554 is the one that works; 2020 is for the Tapo app's own protocol.

### 2. Home Assistant → ping

This is what makes the dashboard measure anything. Add one `ping` config entry per camera —
Settings → Devices & Services → Add Integration → Ping, then the camera's IP address. Do it five
times.

Then rename the entities, because ping names them after the IP address. Full recipe, including a
script that does all of it over the API, is in
[`collector/README.md`](collector/README.md).

### 3. Home Assistant → InfluxDB

Add this device's entities to the `include:` filter of your `influxdb:` block.
Restricting the export with `include` keeps the database small and the queries fast —
exporting all of Home Assistant is what makes a Raspberry Pi's Grafana feel slow six
months later.

```yaml
# configuration.yaml
influxdb:
  host: 127.0.0.1
  port: 8086
  database: homeassistant
  max_retries: 3
  measurement_attr: entity_id
  include:
    entity_globs:
      - camera.kamera_*
      - camera.chuangmi_*
      - binary_sensor.kamera_*_cevrimici
      - sensor.kamera_*_gecikme
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i kamera
```

### 4. Dashboard and alerts

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh tapo-camera-fleet
```

This creates the datasource, the `Tapo` folder, the dashboard and the alert
rules.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py tapo-camera-fleet
```

## Alert rules

| Rule | Fires when | Severity | For |
|---|---|---|---|
| `tapo-cam-hol-offline` | `binary_sensor.kamera_hol_cevrimici` below 1 | critical | 20m |
| `tapo-cam-salon-offline` | `binary_sensor.kamera_salon_cevrimici` below 1 | critical | 20m |
| `tapo-cam-ofis-offline` | `binary_sensor.kamera_ofis_cevrimici` below 1 | critical | 20m |
| `tapo-cam-bahce-offline` | `binary_sensor.kamera_bahce_cevrimici` below 1 | critical | 20m |
| `tapo-cam-balkon-offline` | `binary_sensor.kamera_balkon_cevrimici` below 1 | critical | 20m |

All of them evaluate once a minute and link back to the panel that fired them.
They ship **without a contact point**, so they follow your default notification
policy — a fresh Grafana has none, and nothing will reach you until you create one.
Thresholds are deliberately conservative; tighten them in the UI after provisioning
or in `alerts.json` before it.

See [the shared troubleshooting notes](../../docs/troubleshooting.md#alerts-never-fire)
for why the rule queries carry a 30-day lookback.

## Other models

Any camera Home Assistant can reach over RTSP works — the availability half of this dashboard cares
only about the IP address, not the brand. Add a camera by adding a ping entry, a row to the two
timelines and one more term to the Fleet tile's regex.

## Troubleshooting

**A camera reads online but its stream will not load.** Ping only proves the network stack is
alive. Tapo units cap concurrent RTSP sessions — around two or three depending on model — so the
fourth card on a dashboard page fails with "Operation not permitted" while the camera is perfectly
healthy. Open one at a time, or use conditional cards so only the selected camera mounts.

**A short outage did not appear.** Ping runs every 5 minutes by default. Anything shorter can pass
between two probes unrecorded. Lower the interval in the ping integration's options if that
matters, at the cost of more points in InfluxDB.

**The Xiaomi rows are empty.** Those cameras come through the Xiaomi Miot Auto integration, which
*does* mark the entity unavailable when the camera is unreachable — and Home Assistant never writes
unavailable states to InfluxDB, so an offline Xiaomi camera is a gap rather than a red bar. Add
ping entries for them too if you want their downtime coloured like the Tapo ones.

**The Fleet tile reads "No data".** It fetches all five cameras with a measurement regex and sums
them in Grafana, using a `joinByField` then a reduce-row transformation. If you renamed the
availability sensors, update the regex in that panel to match.

**All five drop at once.** That is the router or the power, not the cameras. The
[Deco dashboard](../tp-link-deco-x50) is the one to look at next.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
