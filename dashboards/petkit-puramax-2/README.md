# Petkit Puramax 2 Litter Box

A litter box is a health monitor that happens to also handle waste, and this dashboard is built
that way round. The consumables and alarms are the day-to-day half; the weight trend and the visit
frequency are the half worth checking weekly.

One panel deserves reading before you need it. **Frequent use** is Petkit's flag for a cat visiting
unusually often, and in a male cat that is the classic presentation of a urinary blockage — a
same-day emergency. It ships as a critical alert for that reason.

| | |
|---|---|
| **Dashboard UID** | `petkit-puramax2` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `sensor.totolet_*` and others |
| **Default range** | last 7 days, refresh 30s |
| **Grafana folder** | Petkit (`gd-petkit`) |
| **Alerts** | 1 rule in `alerts.json` |

## Panels

| Panel | What it tells you |
|---|---|
| Litter Level | How full the litter reservoir is, as the unit's own depth sensor sees it |
| Litter Weight | Weight of litter in the drum |
| State | What the box is doing, and whether Petkit's cloud can still see it |
| Waste Bin | The two things that stop a clean cycle |
| Cat Weight | Weight from the last visit |
| Signal | Wi-Fi signal at the box |
| Consumables | Everything on the box that runs out |
| Usage Today | Visit count and mean duration for the current day |
| Last Visit | Timestamp and length of the most recent visit |
| Error | Fault text from the box and from the K3 spray unit |
| Cat Weight Trend | Measured weight per visit against the figure entered in the app |
| Litter Level and Weight | The slow sawtooth of a litter box: a gradual decline as clumps are removed, then a vertical step when you refill |
| **Activity and Settings** | *row* |
| Occupancy and Alarms | Every event the box raises, on one line each |
| Automation Settings | The settings that decide when the box rakes |

## Install

### 1. Home Assistant → Petkit

Install the [Petkit Smart Devices integration](https://github.com/Jezza34000/homeassistant_petkit)
through HACS and sign in with the Petkit account the box is registered to. Everything comes through
Petkit's cloud, so readings lag the physical box by up to a minute and stop entirely if their
servers are down — the **State** tile's Connection field is how you tell that apart from a box that
has lost Wi-Fi.

Entities follow the names in the Petkit app: the box is `Totolet` here and the cat is `Müezza`,
giving `sensor.totolet_litter_level` and `sensor.muezza_last_weight_measurement`.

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
      - sensor.totolet_*
      - binary_sensor.totolet_*
      - switch.totolet_*
      - sensor.muezza_*
      - number.muezza_*
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i totolet
```

### 3. Dashboard and alerts

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh petkit-puramax-2
```

This creates the datasource, the `Petkit` folder, the dashboard and the alert
rules.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py petkit-puramax-2
```

## Alert rules

| Rule | Fires when | Severity | For |
|---|---|---|---|
| `petkit-frequent-use` | `binary_sensor.totolet_frequent_use_detection` above 0 | critical | 30m |

All of them evaluate once a minute and link back to the panel that fired them.
They ship **without a contact point**, so they follow your default notification
policy — a fresh Grafana has none, and nothing will reach you until you create one.
Thresholds are deliberately conservative; tighten them in the UI after provisioning
or in `alerts.json` before it.

See [the shared troubleshooting notes](../../docs/troubleshooting.md#alerts-never-fire)
for why the rule queries carry a 30-day lookback.

## Other models

The Purobot Ultra and Purobot Max Pro share most of this entity set; the camera-derived sensors on
those models have no panels here. The K3 spray unit's entities appear as `*_spray_*` and are
already on the dashboard — delete those series if you do not have one.

## Troubleshooting

**The N60 cartridge reads -1.** No N60 unit is fitted. That is why the Consumables gauge shows only
the N50 one — add the N60 series back if you have that accessory.

**The weight trend is a scatter of noise.** It is a scale under a moving cat, not a vet's scale.
Individual readings vary by a hundred grams or more. Widen the range to a month; the trend across
weeks is the signal, and it is a genuinely useful one.

**Visit count is low in the morning.** Petkit resets `times_used` and `average_use` at midnight.
A low number at 8am means the night was quiet, not that the sensor failed.

**Clumps are piling up but there is no error.** Check the **Automation Settings** timeline before
assuming a mechanical fault. Auto clean switched off, or Do not disturb left on from a holiday,
explains most of it.

**Everything went stale at once.** Look at the Signal panel and the Connection field. Below about
-75 dBm the box's events stop reaching the cloud, and the usage counters go with them.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
