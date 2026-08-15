# Petkit Eversweet Max Water Fountain

A pet water fountain with a battery, which means two failure modes rather than one: it can run out
of water, and it can run out of charge. Both are on the top row.

Daily drink count is the panel to watch over weeks. A cat drinking noticeably more than usual for
several days is worth a vet's attention, and so is one that stops — this is the sort of change
nobody notices by eye.

| | |
|---|---|
| **Dashboard UID** | `petkit-eversweet` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `sensor.sebil_*` and others |
| **Default range** | last 7 days, refresh 30s |
| **Grafana folder** | Petkit (`gd-petkit`) |
| **Alerts** | 1 rule in `alerts.json` |

## Panels

| Panel | What it tells you |
|---|---|
| Battery | Charge in the fountain's internal battery |
| On Mains | Whether the fountain is plugged in |
| Filter | Life left in the carbon filter, counted down from running hours |
| Drinks Today | Visits to the fountain today, detected by the pet sensor |
| Purified Water | The unit's cumulative purification cycle count |
| Pump | Whether the pump is circulating right now |
| Battery and Supply Voltage | Charge on the left axis, the two voltages on the right |
| Drinking Activity | The daily drink counter, which sawtooths back to zero at midnight, against cumulative energy |
| **Alarms and Settings** | *row* |
| Alarms | Every flag the fountain raises |

## Install

### 1. Home Assistant → Petkit

Install the [Petkit Smart Devices integration](https://github.com/Jezza34000/homeassistant_petkit)
through HACS and sign in with the Petkit account. The fountain is a Bluetooth device relayed
through the Petkit cloud, so updates arrive in bursts rather than continuously.

Entities follow the app's name for it — `Sebil` here, giving `sensor.sebil_battery` and so on.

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
      - sensor.sebil_*
      - binary_sensor.sebil_*
      - switch.sebil_*
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i sebil
```

### 3. Dashboard and alerts

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh petkit-eversweet-max
```

This creates the datasource, the `Petkit` folder, the dashboard and the alert
rules.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py petkit-eversweet-max
```

## Alert rules

| Rule | Fires when | Severity | For |
|---|---|---|---|
| `petkit-fountain-water-low` | `binary_sensor.sebil_water_lack_warning` above 0 | critical | 30m |

All of them evaluate once a minute and link back to the panel that fired them.
They ship **without a contact point**, so they follow your default notification
policy — a fresh Grafana has none, and nothing will reach you until you create one.
Thresholds are deliberately conservative; tighten them in the UI after provisioning
or in `alerts.json` before it.

See [the shared troubleshooting notes](../../docs/troubleshooting.md#alerts-never-fire)
for why the rule queries carry a 30-day lookback.

## Other models

The Eversweet Solo SE and Eversweet 3 Pro report a subset — no battery on the mains-only models, so
the battery panels stay empty. Delete them or leave them; nothing else changes.

## Troubleshooting

**The drink counter under-reports.** Off the mains the fountain runs the pump on a duty cycle to
save battery, and the pet sensor only detects visits while it is circulating. The **On Mains** tile
is on the top row for exactly this reason.

**Supply voltage sags under 5 V.** The USB adaptor or the cable, not the fountain. It is the first
thing to swap when the pump stutters, and it is cheaper than the pump.

**Purified water climbs without units.** It is a cumulative cycle counter. Petkit publishes no unit
for it and it is not litres.

**The drink count sawtooths to zero every night.** Petkit resets it at midnight. The chart uses
`max()` per bucket so the daily peak survives the resampling.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
