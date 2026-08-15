# Dyson Pure Hot+Cool

Everything a Dyson Pure Hot+Cool measures about the air, plus what the machine itself was doing at
the time. Particulates and gas indices across the top, filter life and operating mode below them,
then the history charts that make a spike explainable — cooking, a candle, someone spraying
furniture polish.

The machine only samples the air while it is running, or while **Continuous Monitoring** is on. The
timeline row exists so you can tell a genuinely clean hour from an hour when nothing was measured;
the difference is a flat line at the last value rather than a line at zero.

| | |
|---|---|
| **Dashboard UID** | `dyson-hot-cool` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `sensor.dyson_pure_hot_cool_*` and others |
| **Default range** | last 12 hours, refresh 30s |
| **Grafana folder** | Dyson (`gd-dyson`) |
| **Alerts** | none — see below |

## Panels

| Panel | What it tells you |
|---|---|
| PM2.5 | Fine particulates, the fraction that reaches the lungs |
| PM10 | Coarse particulates: dust, pollen, textile fibres |
| NO2 Index | Nitrogen dioxide, on Dyson's unitless 0-10 index rather than a concentration |
| VOC Index | Volatile organic compounds on the same 0-10 index: cleaning products, paint, aerosols, cooking |
| Temperature | Air temperature at the intake |
| Humidity | Relative humidity |
| Operating Mode | Mode is what you asked for (off / cool / heat); Action is what the machine is doing right now |
| Fan | Fan speed as a percentage of maximum, and whether it is following Auto (the machine sets the speed from the air quality readings) or a fixed Normal speed |
| Airflow | Whether the head is sweeping, and which way air leaves it |
| Filter Life | Percentage of rated life left in each filter, counted by running hours rather than by anything the machine measures in the air |
| Particulates | Both particulate readings over the selected window |
| Gas Indices | The two gas indices on their shared 0-10 scale |
| Temperature, Humidity and Setpoint | Measured air temperature against the requested setpoint, with humidity on the right axis |
| **Operation and Energy** | *row* |
| What the Machine Was Doing | On/off history for the fan and its three switches |
| Estimated Power and Energy | These two come from Home Assistant template sensors that estimate draw from the fan speed - there is no power meter in the machine |

## Install

### 1. Home Assistant → Dyson

Install the [ha-dyson integration](https://github.com/libdyson-wg/ha-dyson) through HACS and add
your machine with its serial number and Wi-Fi credentials from the sticker under the base. It
speaks to the machine over local MQTT — no Dyson cloud account is involved once it is set up, so
readings arrive in seconds rather than minutes.

You should end up with `sensor.dyson_pure_hot_cool_pm_2_5` and friends, a `fan` entity and a
`climate` entity.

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
      - sensor.dyson_*
      - climate.dyson_*
      - fan.dyson_*
      - switch.dyson_*
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i dyson
```

### 3. Dashboard

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh dyson-pure-hot-cool
```

This creates the datasource, the `Dyson` folder and the dashboard.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py dyson-pure-hot-cool
```

## Alert rules

No alert rules ship with this dashboard. Air quality and filter life are things you read off
the dashboard when you look at it, not things worth a push notification: PM2.5 crosses 35 every
time someone cooks, and a filter at 9% life works exactly as well as one at 11%. The panels
colour-code both, which is where that information belongs.

Only faults that mean a device has stopped doing its job — offline, overheating, error code —
are alerted on in this repository. See [`docs/conventions.md`](../../docs/conventions.md#alert-rules).
## Other models

The TP04 Pure Cool exposes the same sensors without heating; drop the setpoint series and the rest
works. The HP06 Cryptomic adds a formaldehyde sensor this dashboard has no panel for. Older
machines (DP01, HP02) report PM2.5 and PM10 as a single combined "dust" figure and need the
particulate panels rewritten.

## Troubleshooting

**The air quality lines are flat, not zero.** Continuous Monitoring is off and the fan is off, so
the machine has stopped sampling. Switch it on from the dashboard's timeline row or in the Dyson
app; the cost is about a watt.

**Filter life does not move.** It is a running-hours countdown, not a measurement — a machine used
two hours a day takes months to shift a percent. It also does not reset itself: hold the button on
the remote after fitting a new filter.

**PM2.5 and PM10 disagree wildly.** They should not: PM10 includes PM2.5 and can never be lower.
If it is, the sensor needs cleaning — the intake accumulates dust that biases the smaller channel.

**The heat panels do nothing.** You have a Pure Cool (TP-series) rather than a Hot+Cool. Delete
the setpoint series from the temperature chart; everything else applies unchanged.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
