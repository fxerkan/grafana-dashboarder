# Philips AC2939 Air Purifier

A Philips Series 2000i, which is a purifier and nothing else — no fan mode, no humidifier, and
three separate filter cartridges instead of two. The third one is the reason this has its own
dashboard rather than sharing the AMF870's: the carbon layer wears out on its own schedule and is
the one people forget.

PM2.5, allergen index and TVOC across the top, all three filters in one bar gauge, then history.

| | |
|---|---|
| **Dashboard UID** | `philips-ac2939` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `sensor.depo_*` and others |
| **Default range** | last 12 hours, refresh 30s |
| **Grafana folder** | Philips (`gd-philips`) |
| **Alerts** | none — see below |

## Panels

| Panel | What it tells you |
|---|---|
| PM2.5 | Fine particulates at the intake, WHO 24-hour guideline 15 ug/m3 in amber |
| Allergen Index | Philips' Indoor Allergen Index, 1-12, weighted towards larger allergenic particles rather than combustion smoke |
| TVOC | Total volatile organic compounds, reported as an index |
| Fan Speed | Speed as a percentage of maximum |
| Wi-Fi Signal | Signal strength at the unit |
| Mode | Speed programme and the reading Auto follows |
| Runtime | Hours since the unit was last switched off at the mains - the counter behind the filter percentages |
| Filter Life | Percentage of rated life left in each filter |
| Air Quality | PM2.5 in ug/m3 on the left, the two 1-12 indices on the right |
| **Operation and Energy** | *row* |
| Switch State | On/off history for the unit and its panel controls |
| Estimated Power and Energy | Estimated draw and cumulative energy from Home Assistant template sensors - neither purifier reports power |

## Install

### 1. Home Assistant → Philips

Install [philips-airpurifier-coap](https://github.com/kongo09/philips-airpurifier-coap) through
HACS and add the unit by IP address. Give it a reserved DHCP address first — the integration finds
it by IP and does not rediscover it.

Entities follow the device name. Here it is `Depo`, giving `sensor.depo_pm2_5`, `fan.depo` and so
on.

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
      - sensor.depo_*
      - fan.depo
      - switch.depo_*
      - select.depo_*
      - light.depo_*
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i depo
```

### 3. Dashboard

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh philips-air-purifier-ac2939
```

This creates the datasource, the `Philips` folder and the dashboard.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py philips-air-purifier-ac2939
```

## Alert rules

No alert rules ship with this dashboard. PM2.5 crosses the WHO guideline every time someone
cooks, and filter life is a slow slide better read off the dashboard than pushed to a phone.
Neither is a fault.

Only faults that mean a device has stopped doing its job — offline, overheating, error code —
are alerted on in this repository. See [`docs/conventions.md`](../../docs/conventions.md#alert-rules).
## Other models

The AC2889/10 is the same generation with the same three-filter arrangement and works with the
device name substituted. The AC3259 adds a separate gas sensor with its own entity.

## Troubleshooting

**TVOC is labelled in litres.** The integration sends no unit for it, so Home Assistant guesses.
It is an index on roughly the same 1-12 scale as the allergen index.

**Fan speed only ever reads 33, 67 or 100.** The AC2939 has three physical speeds. That is the
whole range.

**The air quality lines are flat at a plausible value.** The unit was switched off. It only
samples while powered, and Home Assistant carries the last reading forward rather than writing a
gap. The timeline row tells you which it was.

**One filter bar is empty.** Not every firmware reports all three. If `sensor.depo_pre_filter` is
missing from `SHOW MEASUREMENTS`, delete that series from the bar gauge — the other two are
unaffected.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
