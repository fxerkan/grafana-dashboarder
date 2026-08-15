# Tapo L510 Smart Bulb

A single dimmable bulb does not generate much data, so this dashboard is about the three questions
that actually come up: how long has it been on, is it getting a usable Wi-Fi signal, and is it
cooking itself in an enclosed fitting.

The default range is seven days rather than twelve hours, because a bulb's interesting behaviour
is a weekly pattern rather than an hourly one.

| | |
|---|---|
| **Dashboard UID** | `tapo-l510` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `light.salon_l510` and others |
| **Default range** | last 7 days, refresh 30s |
| **Grafana folder** | Tapo (`gd-tapo`) |
| **Alerts** | 1 rule in `alerts.json` |

## Panels

| Panel | What it tells you |
|---|---|
| State | Whether the bulb is lit |
| Brightness | Current brightness |
| Signal | Wi-Fi signal as the bulb reports it: a 0-3 bar count, not dBm |
| Health | Two things the bulb reports about itself |
| Preset | Which of the bulb's stored brightness presets is selected |
| Brightness over Time | Measured brightness against whatever an automation last asked for |
| Hours Lit per Day | Hours the bulb spent lit, per day |
| **Detail** | *row* |
| On/Off and Health History | Everything the bulb reports as on or off, on one timeline |
| Lighting Circuit Power and Energy | The L510 has no power meter |

## Install

### 1. Home Assistant → Tapo

Two integrations work. The built-in **TP-Link Smart Home** integration handles the L510 over the
local network and is the simpler choice. The
[Tapo Controller HACS integration](https://github.com/petretiandrea/home-assistant-tapo-p100)
exposes more — the overheat flag, cloud connectivity and signal level panels on this dashboard come
from it, and they are absent with the built-in one.

Whichever you use, the bulb needs a reserved DHCP address.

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
      - light.salon_l510
      - sensor.salon_l510_*
      - binary_sensor.salon_l510_*
      - select.salon_l510_*
      - switch.salon_l510_*
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i salon_l510
```

### 3. Dashboard and alerts

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh tapo-l510-bulb
```

This creates the datasource, the `Tapo` folder, the dashboard and the alert
rules.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py tapo-l510-bulb
```

## Alert rules

| Rule | Fires when | Severity | For |
|---|---|---|---|
| `tapo-l510-overheated` | `binary_sensor.salon_l510_asiri_isinmis` above 0 | critical | 30m |

All of them evaluate once a minute and link back to the panel that fired them.
They ship **without a contact point**, so they follow your default notification
policy — a fresh Grafana has none, and nothing will reach you until you create one.
Thresholds are deliberately conservative; tighten them in the UI after provisioning
or in `alerts.json` before it.

See [the shared troubleshooting notes](../../docs/troubleshooting.md#alerts-never-fire)
for why the rule queries carry a 30-day lookback.

## Other models

The L520 and L530 work with the brightness and on/off panels; the L530's colour attributes have no
panels here. The signal, overheat and cloud panels need the HACS integration on any of them.

## Troubleshooting

**The on/off series just stops rather than reading off.** Someone switched the bulb off at the
wall. It leaves the network entirely, Home Assistant marks it unavailable, and unavailable states
are not written to InfluxDB. A gap in every row of the timeline at once is a wall switch; a clean
transition to off is the app or an automation.

**Brightness reads 0-255 somewhere.** Home Assistant stores it that way. Every query on this
dashboard rescales by `* 100 / 255`; if you add a panel in the UI, remember to do the same.

**Target brightness is empty.** That series expects a template sensor called
`sensor.salon_lambasi_hedef_parlaklik` holding what your automations last asked for. If you do not
have one, delete the series — the measured line stands on its own.

**Overheat keeps firing.** The bulb is in a closed or downward-facing fitting with no airflow and
is dimming itself to survive. Moving it is the only real fix; ignoring it shortens the bulb's life
rather than damaging the fitting.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
