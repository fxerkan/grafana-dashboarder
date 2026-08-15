# Fujitsu Airstage ASYG24KMTE

Indoor, outdoor and requested temperature on one chart, because that is the picture that answers
"is the air conditioner keeping up". Underneath it: hours run per day, every Airstage feature
switch on a timeline, and — in a collapsed row — the two raw protocol values worth watching.

The unit reports a requested mode rather than what the compressor is doing, so "Cooling" does not
mean cooling right now. The **To Go** tile is the honest version: indoor temperature minus
setpoint.

| | |
|---|---|
| **Dashboard UID** | `fujitsu-asyg24` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `climate.aabbccddeeff` and others |
| **Default range** | last 12 hours, refresh 30s |
| **Grafana folder** | Fujitsu (`gd-fujitsu`) |
| **Alerts** | 1 rule in `alerts.json` |

## Panels

| Panel | What it tells you |
|---|---|
| Mode | What the indoor unit is being asked to do |
| Setpoint | Requested room temperature |
| Indoor | Temperature at the indoor unit's return-air sensor, up near the ceiling |
| Outdoor | Temperature at the outdoor unit |
| To Go | Indoor temperature minus setpoint |
| Fan | Fan speed setting and where the vertical louvre is pointing |
| Temperatures | The three temperatures that explain everything else on this dashboard |
| **Power and Running Time** | *row* |
| Estimated Power and Energy | Estimated draw and cumulative energy from Home Assistant template sensors |
| Hours Run per Day | Hours the indoor unit spent powered, per day |
| **Features and Faults** | *row* |
| Feature Switches | On/off history for every Airstage feature switch |
| **Raw Protocol Counters (advanced)** | *row* |
| Consumption Counter Rate | The Airstage protocol exposes a monotonic pow_cons counter and documents no unit for it |
| Error Code | Airstage fault code, 0 when healthy |

## Install

### 1. Home Assistant → Airstage

Install the [Fujitsu Airstage integration](https://github.com/danielkaldheim/ha_fujitsu_airstage)
through HACS and sign in with the Airstage account the indoor unit is registered to. The unit needs
its Wi-Fi module commissioned in the Airstage app first.

Entities are named after the unit's MAC address, which is unavoidable and ugly:
`climate.aabbccddeeff`, `sensor.aabbccddeeff_indoor_temperature`. Yours will carry a different MAC
— see the note under **Adapting it** below.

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
      - climate.aabbccddeeff
      - sensor.aabbccddeeff_*
      - switch.aabbccddeeff_*
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i aabbccddeeff
```

### 3. Dashboard and alerts

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh fujitsu-airstage-asyg24kmte
```

This creates the datasource, the `Fujitsu` folder, the dashboard and the alert
rule.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py fujitsu-airstage-asyg24kmte
```

## Alert rules

| Rule | Fires when | Severity | For |
|---|---|---|---|
| `fujitsu-error-code` | `climate.aabbccddeeff` above 0 | critical | 15m |

All of them evaluate once a minute and link back to the panel that fired them.
They ship **without a contact point**, so they follow your default notification
policy — a fresh Grafana has none, and nothing will reach you until you create one.
Thresholds are deliberately conservative; tighten them in the UI after provisioning
or in `alerts.json` before it.

See [the shared troubleshooting notes](../../docs/troubleshooting.md#alerts-never-fire)
for why the rule queries carry a 30-day lookback.

## Adapting it — you must do this

**Every measurement here contains the MAC address `aabbccddeeff`, which is a placeholder.** The
Airstage integration names entities after the indoor unit's MAC, and this repository is public, so
shipping one household's real MAC was not an option. Out of the box this dashboard queries a device
that does not exist and every panel is empty.

Find yours under Settings → Devices → your Airstage unit in Home Assistant, or:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep climate
```

Then map the placeholder to it once, in the gitignored substitutions file:

```bash
cp ../../_credentials/substitutions.env.example ../../_credentials/substitutions.env
echo 'aabbccddeeff=a1b2c3d4e5f6' >> ../../_credentials/substitutions.env   # your MAC, lowercase
../../scripts/provision.sh fujitsu-airstage-asyg24kmte
../../scripts/check-queries.py fujitsu-airstage-asyg24kmte
```

`provision.sh` and `check-queries.py` both apply that map, so the committed JSON never needs
editing and a `git pull` never clobbers your substitution. Editing `dashboard.json` directly works
too; it just means carrying a permanent local diff.

## Other models

Any Airstage ASYG indoor unit with a Wi-Fi module exposes this entity set. AOYG outdoor units
without an indoor pairing give you the outdoor temperature and nothing else. The feature switches
vary by model — a unit without a Powerful mode simply has no `switch.<mac>_powerful` entity, and
that row of the timeline stays empty.

## Troubleshooting

**Outdoor temperature reads far too high on a hot afternoon.** The sensor sits in the condenser's
own exhaust. Read its shape, not its absolute value; it is useful for spotting when the outdoor
unit is working hard and useless as a weather station.

**Indoor temperature reads warmer than the room feels.** The return-air sensor is at the top of
the indoor unit, near the ceiling, which is exactly where the warm air collects while cooling. A
1-2 C offset is normal and is why the unit overshoots slightly at low setpoints.

**The consumption counter panel means nothing to me.** That is fair. `pow_cons` is a monotonic
counter the Airstage protocol exposes with no documented unit. The panel shows its rate of change,
which tracks how hard the unit is working. To turn it into watt-hours, run a clamp meter on the
outdoor unit's supply for a day and work out the scale factor.

**I want an alert when the room never reaches its setpoint.** There used to be one and it was
removed: on a hot afternoon it is true and useless, and it fired most days. The `Setpoint vs room`
panel shows the same thing at a glance. If you want it back, the rule shape is a threshold of 3 C
on `current_temperature` with a `for` of four hours — but see
[`docs/conventions.md`](../../docs/conventions.md#alert-rules) first.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
