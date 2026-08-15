# TP-Link Deco X50 Mesh

Two Deco nodes, the WAN link behind them, and the Speedtest results that tell you whether a slow
evening was your line or the far end. The client-count chart is stacked deliberately: devices
roaming between nodes show as one line falling while the other rises with a flat total, which is
the mesh working rather than a fault.

The availability row at the bottom is the one to read first when something is wrong. All three rows
dropping together is a power cut; the internet row alone is the ISP.

| | |
|---|---|
| **Dashboard UID** | `deco-x50` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `sensor.hallway_*` and others |
| **Default range** | last 24 hours, refresh 30s |
| **Grafana folder** | TP-Link (`gd-tp-link`) |
| **Alerts** | 2 rules in `alerts.json` |

## Panels

| Panel | What it tells you |
|---|---|
| Internet | Whether the main node has a working WAN connection |
| Mesh Nodes | Each Deco unit's link to the mesh |
| Clients | Devices associated with each node right now |
| Throughput | Instantaneous WAN throughput across the whole mesh, as the Deco reports it in kilobytes per second |
| Last Speed Test | The most recent Speedtest result |
| WAN Throughput | Traffic through the mesh, with each node's share underneath the total |
| **Nodes and Line Quality** | *row* |
| Connected Clients | Clients per node, stacked into the household total |
| Speedtest History | Every Speedtest result in the window |
| Availability | Uptime for the WAN link and each mesh node |

## Install

### 1. Home Assistant → Deco

Install the [tplink_deco integration](https://github.com/amosyuen/ha-tplink-deco) through HACS and
sign in with the local Deco admin password — the app account will not do. Point it at the main
node's IP address; it discovers the satellites itself.

### 2. Home Assistant → Speedtest

The built-in **Speedtest.net** integration provides the three speedtest sensors. Set its interval
to something civil — hourly is plenty, and each run saturates the line while it happens.

### 2. Home Assistant → InfluxDB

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
      - sensor.hallway_*
      - sensor.ofis_*
      - binary_sensor.*_deco_*
      - sensor.total_down
      - sensor.total_up
      - sensor.speedtest_*
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i hallway
```

### 3. Dashboard and alerts

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh tp-link-deco-x50
```

This creates the datasource, the `TP-Link` folder, the dashboard and the alert
rules.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py tp-link-deco-x50
```

## Alert rules

| Rule | Fires when | Severity | For |
|---|---|---|---|
| `deco-internet-down` | `binary_sensor.hallway_deco_internet_online` below 1 | critical | 10m |
| `deco-node-offline` | `binary_sensor.ofis_deco_deco_online` below 1 | critical | 20m |

All of them evaluate once a minute and link back to the panel that fired them.
They ship **without a contact point**, so they follow your default notification
policy — a fresh Grafana has none, and nothing will reach you until you create one.
Thresholds are deliberately conservative; tighten them in the UI after provisioning
or in `alerts.json` before it.

See [the shared troubleshooting notes](../../docs/troubleshooting.md#alerts-never-fire)
for why the rule queries carry a 30-day lookback.

## Other models

The X20, X60 and XE75 report the same entity set through the same integration. Node names come
from what you called them in the Deco app, so substitute them throughout.

## Troubleshooting

**Throughput looks lower than the speedtest says.** The Deco polls every 30 seconds by default, so
short bursts are averaged into nothing. This chart is for spotting sustained load, not individual
downloads.

**A speedtest spike ruins the throughput chart.** It would — the test saturates the line on
purpose. Correlate the two charts before concluding anything about a period that contains one.

**Client counts jumped overnight.** Guests, or a device that changed MAC address. Deco's client
list is the place to check; Home Assistant only reports the count.

**A third node is missing.** This dashboard ships with two. Add the third by copying a series in
the client-count and availability panels and changing the measurement name — the pattern is
identical in both.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
