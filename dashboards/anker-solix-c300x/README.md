# Anker Solix C300X

![Anker Solix C300X dashboard](assets/dashboard.png)

Full picture of an Anker Solix C300X portable power station: state of charge, what is flowing in,
what is flowing out of each port, temperature, battery health and how long you have left. Data
comes from Home Assistant, which stores the Solix sensors in InfluxDB.

Four alert rules are included, so the battery running low or the unit running hot reaches you
instead of waiting to be noticed on a dashboard.

| | |
|---|---|
| **Dashboard UID** | `anker-c300x` |
| **Datasource UIDs** | `ha-influx` (required) · `rpi-power-influx` (optional, for the Pi row) |
| **Database** | `homeassistant`, measurements `sensor.solix_c300x_*` |
| **Default range** | last 12 hours, refresh 30s |
| **Alerts** | 4 rules in `alerts.json` |

## Panels

| Panel | What it tells you |
|---|---|
| State of Charge | Battery percentage, as a gauge |
| Temperature | Current unit temperature |
| Power Mode | Which operating mode the station reports |
| Battery | Stored energy against nominal capacity |
| Remaining Usage Time | Runtime left at the current discharge rate |
| Input Ports | AC and solar input, per port |
| Output Ports | AC and DC output state |
| USB Ports | Per-port USB draw |
| Device Health | Status, connectivity and error flags |
| Charge Level and Power Flow | SoC against charge/discharge power over time — the main chart |
| Temperature History | Temperature trend, for spotting heat under sustained load |
| *Raspberry Pi powered by the station* | Optional row: the Pi's own draw next to the station's output |

### The optional Raspberry Pi row

The last row compares the station's output against a Raspberry Pi's measured consumption — useful
when the Pi is what the station is powering, to see how much of the output it actually accounts
for. It queries the `rpi-power-influx` datasource from the
[Raspberry Pi 5 Power](../raspberry-pi-5-power) dashboard.

**If you do not run that collector, just delete the row.** Everything above it works standalone.

## Install

### 1. Home Assistant → Solix

Install the [Anker Solix integration](https://github.com/thomluther/ha-anker-solix) through HACS and
sign in with the Anker account the station is registered to. You should end up with entities named
like `sensor.solix_c300x_state_of_charge`.

> The queries in this dashboard use the entity IDs Home Assistant generates for a device named
> `Solix C300X`. If yours differ — a second unit, a renamed device, a different locale — edit the
> measurement names in the panel queries to match. Check what you actually have with:
> `influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep solix`

### 2. Home Assistant → InfluxDB

```yaml
# configuration.yaml
influxdb:
  host: 127.0.0.1
  port: 8086
  database: homeassistant
  max_retries: 3
  default_measurement: state
  include:
    entity_globs:
      - sensor.solix_c300x_*
      - number.solix_c300x_*
      - binary_sensor.solix_c300x_*
```

Restricting the export with `include` keeps the database small and the queries fast. Restart Home
Assistant, then confirm data is arriving before importing the dashboard.

### 3. Dashboard and alerts

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh anker-solix-c300x
```

This creates the datasources, the `Power Monitoring` folder, the dashboard and the four alert
rules. The rules are written with `X-Disable-Provenance`, so they stay editable in the Grafana UI
afterwards.

To import the dashboard but not the alerts: `SKIP_ALERTS=1 ../../scripts/provision.sh anker-solix-c300x`.

## Alert rules

| Rule | Fires when | Severity | For |
|---|---|---|---|
| `anker-soc-low-50` | Charge between 20% and 50% | warning | 5m |
| `anker-soc-low-20` | Charge below 20% | critical | 5m |
| `anker-temp-high` | Temperature above the warning threshold | warning | 5m |
| `anker-temp-critical` | Temperature above the critical threshold | critical | 5m |

All four evaluate once a minute and link back to the relevant panel.

**They ship without a contact point**, so they follow whatever your default notification policy is.
A fresh Grafana has no contact points at all, so nothing will reach you until you create one
(Alerting → Contact points) and either make it the default policy's target or pin the rules to it:

```bash
GRAFANA_ALERT_RECEIVER='My Email' ../../scripts/provision.sh anker-solix-c300x
```

The thresholds are deliberately conservative. Edit them in the UI after provisioning, or in
`alerts.json` before it.

## Other Solix models

The C300 (non-X) shares most sensors and largely works with the entity names edited. Larger models
(C800, F2000/F3800) expose additional ports this dashboard has no panels for — the SoC, power flow
and temperature panels still apply. If you adapt it to another model, please
[contribute it back](../../CONTRIBUTING.md) as its own folder.

## Troubleshooting

**All panels are empty.** Home Assistant is not writing to InfluxDB, or the entity names differ.
Run `SHOW MEASUREMENTS` as above and compare with the panel queries.

**Some panels work, others do not.** Normal when an entity is unavailable — the Solix cloud API
does not report every field on every model or firmware.

**Alerts never fire.** Check Alerting → Alert rules that the group interval is 60s, and that the
contact point is one you actually receive.

**Values freeze for minutes.** The integration polls Anker's cloud, not the unit directly; update
latency of a minute or more is expected and is not a dashboard problem.
