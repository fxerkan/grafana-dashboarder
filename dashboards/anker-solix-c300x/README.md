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
| Temperature | Current unit temperature to one decimal, coloured against the critical bands |
| Power Mode | Which operating mode the station reports |
| Battery | Stored energy against nominal capacity, each in its own colour |
| Remaining Usage Time | Runtime left at the current discharge rate |
| Input Ports | AC and solar input, per port |
| Output Ports | AC and DC output state |
| USB Ports | Per-port USB draw |
| Device Health | WiFi signal and firmware version |
| Battery % | Charge level as a graded bar — green from 60%, amber under 50%, red under 20% |
| Charge Level and Power Flow | SoC against every measured power path over time — the main chart |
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

This creates the datasources, the `Anker` folder, the dashboard and the four alert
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

**The rule queries carry the same 30-day lookback as the tiles**, and for the same reason. They
used to read `WHERE $timeFilter` over a 24-hour window, which looks reasonable until you remember
that Home Assistant writes only on change. A station left sitting at 15%, or a unit holding a
steady 60 C, stops producing points; the query then returns nothing, the rule goes to `NoData`,
and `noDataState: OK` quietly resolves it. The alert would go silent exactly when the condition
was persisting. The lookback carries the last known reading forward, so the rule keeps firing
until the value actually changes.

**There is no battery-health alert, because there is no battery-health data.** The station
publishes a `state_of_health` attribute on the charge sensor, but it is a byte-for-byte copy of
the charge level — it fell 100 → 86 in lockstep with a single discharge across every one of its
stored points. Nothing in the InfluxDB export carries cell wear, so the `Battery %` panel and the
two charge alerts read the charge value itself and say so.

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

**Status tiles are blank or read "No data" even though the station is online.** Home Assistant
only writes a point to InfluxDB when a state *changes*. Switches, the USB ports, the AC input
limit, the battery capacity and the firmware string can therefore go a day or more without a
single point — after a Home Assistant restart they are written once and then never again until
someone flips them. Two things follow, and the current-value queries are shaped around both:

- A bare `SELECT last("value") FROM "…"` returns the right number, but stamped with the timestamp
  of that old point. Grafana renders a stat or bar gauge from the points inside the panel's time
  range, so a value last written 34 hours ago simply does not appear on a 12-hour dashboard.
  Dropping `WHERE $timeFilter` is *not* enough — the timestamp has to land inside the window.
  Every current-value query therefore reads

  ```sql
  SELECT last("value") FROM "sensor.solix_c300x_usb_c_port_1"
  WHERE time > now() - 30d GROUP BY time(1h) fill(previous)
  ```

  which carries the last known value forward in hourly buckets up to the present one. The 30-day
  lookback and the fixed 1h bucket are deliberate and ignore the dashboard time range: these tiles
  answer "what is it right now", not "what did it do in this window". If you edit one of these
  panels in the Grafana UI, do not let it re-add `WHERE $timeFilter`. An entity that has not
  changed in over 30 days will still go blank; widen the lookback if that is your case.

- String states (battery status, remaining time, firmware) are not numbers, and a stat panel's
  default **Numeric Fields** selection hides them. Every target in the Battery, Remaining Usage
  Time and Device Health panels therefore uses the InfluxDB **table** result format with an
  explicit column name:

  ```sql
  SELECT last("state") AS "Firmware" FROM "sensor.solix_c300x_firmware" …
  ```

  and each of those panels selects exactly those columns — Device Health uses
  `/^(WiFi signal|Firmware)$/`, Battery Health `/^Battery health$/`.
  Do not widen that to `/.*/`: a table result also carries a `Time` column, and `/.*/` renders the
  timestamp as a value of its own, printed on top of the real one. Narrowing it back to **Numeric
  Fields** instead makes the text tiles read "No data" while the query is perfectly healthy.

**A series is missing from the power-flow chart.** Unlike the status tiles, the chart series are
real time range queries (`WHERE $timeFilter`), because a chart is meant to show the selected
window rather than one current value. A port whose reading has not changed inside that window has
no points to draw and no earlier point to carry forward, so its line is simply absent — routinely
true of DC input when nothing is plugged into it, and of the USB-C ports when nothing is charging.
Widen the range to a period that included activity to confirm the series still works.

This has one consequence worth knowing: **USB output power** is the sum of whichever USB ports
have points in the window, so an idle port contributes nothing rather than an explicit zero. The
arithmetic is unaffected while those ports read zero, which is the only time they go quiet.

**Where the two derived series come from.** The station publishes each USB port as its own
measurement and InfluxQL cannot add measurements together, so the four ports are queried
individually and summed in the panel:

| Transformation | Purpose |
|---|---|
| `joinByField` on `Time` | puts every series on one table so rows can be added |
| `calculateField` → sum | `USB-A 1 + USB-C 1..3` = **USB output power** |
| `calculateField` → sum | `AC output power + USB output power` = **Total output power** |
| `organize` | hides the four individual USB series so the chart stays readable |

**Total output power excludes the 12V DC socket.** The station reports that socket's on/off state
and never its draw — there is no `dc_output_power` entity to query — so a load on the car socket
is invisible to the total. The `Output Ports` tile still shows whether it is switched on. The
remaining gap between total output and battery discharge is inverter loss, typically a few watts.

**Alerts never fire.** Check Alerting → Alert rules that the group interval is 60s, and that the
contact point is one you actually receive.

**Values freeze for minutes.** The integration polls Anker's cloud, not the unit directly; update
latency of a minute or more is expected and is not a dashboard problem.
