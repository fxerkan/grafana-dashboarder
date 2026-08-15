# Samsung UE55MU7000 Television

How much the television is actually on, which is a harder number to get than it sounds. The
MU7000 answers the network in standby, so Home Assistant can tell off from unreachable — and that
is what makes hours-per-day measurable at all rather than a guess.

Volume, mute and the DLNA renderer are here too. The renderer is the entity Jellyfin and Plex push
to, and it stays idle while you watch a broadcast channel, which is a useful distinction when you
are trying to work out where the evening went.

| | |
|---|---|
| **Dashboard UID** | `samsung-ue55mu7000` |
| **Datasource UIDs** | `ha-influx` (required) |
| **Database** | `homeassistant`, measurements `media_player.tv_fxtv*` and others |
| **Default range** | last 7 days, refresh 30s |
| **Grafana folder** | Samsung (`gd-samsung`) |
| **Alerts** | none — see below |

## Panels

| Panel | What it tells you |
|---|---|
| Power | Whether the TV is on |
| Volume | Samsung reports volume as a 0.0-1.0 fraction; the query multiplies by 100 so the axis reads as a percentage |
| Muted | Mute state as the TV reports it |
| Media Session | The second media_player entity the TV exposes - its DLNA renderer, which Jellyfin and Plex push to |
| Watched Today | Hours the TV spent switched on over the last 24 hours, regardless of the dashboard's time range |
| Hours On per Day | Daily viewing, in hours |
| Volume | Samsung reports volume as a 0.0-1.0 fraction; the query multiplies by 100 so the axis reads as a percentage |
| **State and Energy** | *row* |
| Power and Session History | Three views of the same television |
| Estimated Power and Energy | Estimated draw from Home Assistant template sensors driven by the on/off state - the TV has no power meter |

## Install

### 1. Home Assistant → Samsung

The built-in **samsungtv** integration discovers the set on the network. Accept the pairing prompt
that appears on the TV screen the first time.

Tizen sets from 2016 onwards also need **Power On by Mobile** (or "Network Standby") enabled in the
TV's own settings, or the set drops off the network completely in standby and every 'off' period
becomes a gap instead of a measurement.

The entity is named after what the TV calls itself on the network — `[TV]FxTV` here, giving
`media_player.tv_fxtv`.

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
      - media_player.tv_fxtv*
      - remote.tv_fxtv
```

`measurement_attr: entity_id` is what makes each entity its own measurement, which is
what every query here assumes. Restart Home Assistant, then confirm data is arriving
before importing the dashboard:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i tv_fxtv
```

### 3. Dashboard

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh samsung-tv-ue55mu7000
```

This creates the datasource, the `Samsung` folder and the dashboard.
Then check it has data, which is a different claim from importing cleanly:

```bash
../../scripts/check-queries.py samsung-tv-ue55mu7000
```

## Alert rules

No alert rules ship with this dashboard. A rule on 'left on' fires during every long film and
every box set, and a television being on is not a fault. The uptime panel already shows it.

Only faults that mean a device has stopped doing its job — offline, overheating, error code —
are alerted on in this repository. See [`docs/conventions.md`](../../docs/conventions.md#alert-rules).
## Other models

Any Tizen Samsung from the MU/NU/RU generations onward gives the same power, volume and mute
entities. Sets older than 2016 use a different protocol with no volume reporting; the power and
hours panels still work.

## Troubleshooting

**Hours-on reads zero for every day.** The TV is dropping off the network in standby, so its 'off'
state is never written. Enable Power On by Mobile / Network Standby in the TV's settings.

**Volume is a number between 0 and 1 somewhere.** Samsung reports it as a fraction; the queries
here multiply by 100. It is also the TV's internal volume, which says nothing about loudness when
a soundbar is doing the work over ARC.

**The DLNA renderer row never moves.** Normal unless you cast to the TV. It reports what Jellyfin
or Plex pushes at it, not what the TV's own apps are playing — Netflix running on the set itself is
invisible to Home Assistant.

**I want a "left on" alert.** There used to be one and it was removed — a six-hour habit nudge
is not a fault detector, and it tripped during every long evening. The uptime panel shows the same
thing without a notification.

Problems that are not specific to this device — empty panels, blank status tiles, text
tiles reading "No data", missing chart series, alerts that never fire — are collected in
[`docs/troubleshooting.md`](../../docs/troubleshooting.md).
