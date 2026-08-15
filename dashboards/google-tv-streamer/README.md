# Google TV Streamer

Usage for a streaming box, and how faithfully it tracks the television it is plugged into. The
second half is the interesting one: the streamer awake with the TV off means something woke it —
a voice command, an app update, or a phone casting at it — and that shows up clearly on the last
row.

No alert rules ship with this dashboard. Nothing a streaming box reports is worth waking someone
for, and a "left on" rule would fire during every long film.

| | |
|---|---|
| **Dashboard UID** | `google-tv-streamer` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `media_player.google_tv_streamer` and others |
| **Default range** | last 7 days, refresh 30s |
| **Grafana folder** | Google (`gd-google`) |
| **Alerts** | none — see below |

## Panels

| Panel | What it tells you |
|---|---|
| State | What the streamer is doing |
| Remote Endpoint | Whether Home Assistant can send key presses to the device |
| Awake Today | Hours the streamer spent awake over the last 24 hours, independent of the dashboard's time range |
| Assumed State | Worth knowing before you trust the rest of this dashboard |
| Hours Awake per Day | Daily usage, in hours, from the remote endpoint's on/off history resampled onto a 5-minute grid |
| Session History | Playback state and power on one timeline |
| **Television it Drives** | *row* |
| Streamer against the TV | The pair that should move together over HDMI-CEC |

## Install

### 1. Home Assistant → Android TV

The built-in **Android TV Remote** integration discovers the streamer. You will be asked to type a
pairing code shown on the television.

It gives a `media_player` and a `remote` entity. The `remote` one is the more reliable power
signal, which is why the hours panels read from it.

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
      - media_player.google_tv_streamer
      - remote.google_tv_streamer
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i google_tv_streamer
```

### 3. Dashboard and alerts

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh google-tv-streamer
```

This creates the datasource, the `Google` folder, the dashboard.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py google-tv-streamer
```

## Alert rules

No alert rules ship with this dashboard. Nothing a streaming box reports is worth waking someone
up for, and a rule on 'left on' would fire during every long film.

## Other models

Chromecast with Google TV and most Android TV boxes expose the same two entities through the same
integration and work unchanged apart from the device name.

## Troubleshooting

**The state sits at `idle` while something is clearly playing.** Google TV does not require apps to
publish transport state, and several popular ones do not. YouTube and the Play Movies app report
it; a good number of third-party apps never do. The `remote` entity still tells you the box is
awake, which is what the hours panels use.

**The Assumed State tile reads "Assumed".** Home Assistant is inferring power from whether the
device answers rather than being told. A streamer that has crashed but still holds its network
stack then reads as awake, and the hours-per-day figure over-counts. Worth knowing before you draw
conclusions from it.

**The last row is empty.** It queries `media_player.tv_fxtv`, the Samsung set from
[that dashboard](../samsung-tv-ue55mu7000). Point it at your own television's entity, or delete
the row.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
