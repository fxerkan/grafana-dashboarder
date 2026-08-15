# Philips Air Performer AMF870

A Philips Air Performer 8000 does two jobs — purify, and move air as a fan — and this dashboard is
built around telling which one it is doing. PM2.5, the allergen index and the gas reading across
the top, filter life and mode below, then history.

It lives in a kitchen here, which is the hardest room for a purifier: frying puts PM2.5 past 100
in under a minute and the unit spends the next quarter of an hour bringing it back. The charts are
laid out to make that cycle readable.

| | |
|---|---|
| **Dashboard UID** | `philips-amf870` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `sensor.mutfak_*` and others |
| **Default range** | last 12 hours, refresh 30s |
| **Grafana folder** | Philips (`gd-philips`) |
| **Alerts** | none — see below |

## Panels

| Panel | What it tells you |
|---|---|
| PM2.5 | Fine particulates measured at the intake |
| Allergen Index | Philips' Indoor Allergen Index, 1-12 |
| Gas Level | The unit's gas/TVOC reading |
| Temperature | Air temperature at the intake |
| Humidity | Relative humidity |
| Wi-Fi Signal | Signal strength at the unit |
| Mode | Preset is the speed programme (auto / sleep / turbo); Function is what the machine is being asked to do - purify, or move air as a fan |
| Driven By | Which reading Auto mode reacts to, and whether a shutdown timer is set |
| Runtime | How long the unit has been running since it was last switched off at the mains |
| Filter Life | Percentage of rated life left in each filter |
| Air Quality | PM2.5 on the left axis in ug/m3, the two indices on the right on their own 1-12 scale |
| Temperature and Humidity | Both readings come from the purifier's own sensors, so they describe the air entering the unit rather than the middle of the room |
| **Operation and Energy** | *row* |
| Switch State | On/off history for the unit and its settings |
| Estimated Power and Energy | Estimated draw and cumulative energy from Home Assistant template sensors - neither purifier reports power |

## Install

### 1. Home Assistant → Philips

Install [philips-airpurifier-coap](https://github.com/kongo09/philips-airpurifier-coap) through
HACS and add the unit by IP address. It talks to the purifier over CoAP on the local network; no
Philips account is needed, but the unit must have a static or reserved DHCP address or the
integration loses it on reboot.

Entities are named after whatever you call the device in Home Assistant. Here it is `Mutfak`, so
the measurements are `sensor.mutfak_pm2_5`, `fan.mutfak` and so on.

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
      - sensor.mutfak_*
      - fan.mutfak
      - switch.mutfak_*
      - select.mutfak_*
      - number.mutfak_*
      - light.mutfak_*
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i mutfak
```

### 3. Dashboard

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh philips-air-performer-amf870
```

This creates the datasource, the `Philips` folder and the dashboard.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py philips-air-performer-amf870
```

## Alert rules

No alert rules ship with this dashboard. PM2.5 spikes whenever someone cooks, filter life is a
slow slide you read off the dashboard, and a weak-Wi-Fi rule fires every time the router
re-balances a band — none of them is a fault, and together they drown the alerts that are.

Only faults that mean a device has stopped doing its job — offline, overheating, error code —
are alerted on in this repository. See [`docs/conventions.md`](../../docs/conventions.md#alert-rules).
## Other models

The AMF765 is the same platform without the temperature sensor. Other Air Performer 8000 units
share the sensor set; the entity suffixes are identical, only the device name changes.

## Troubleshooting

**The gas panel is called "None" in Home Assistant.** That is not a mistake in the dashboard. The
integration exposes the unit's gas reading without a name or a unit, so Home Assistant creates
`sensor.mutfak_none` and labels it litres. It is an index; the panel says so.

**Fan speed shows nothing.** The AMF870 reports `percentage: None` while it is following a preset,
which is most of the time. Read the **Mode** tile instead — that is why this dashboard leads with
preset rather than speed, unlike the AC2939 one.

**Readings freeze but the unit is running.** Check the **Standby sensors** row on the timeline.
With it off the unit stops measuring whenever it is idle, and every air-quality series holds its
last value rather than going to zero.

**Everything went stale at once.** Look at the Wi-Fi panel. CoAP over a weak link fails quietly:
the integration keeps the last values and stops updating rather than marking the entity
unavailable.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
