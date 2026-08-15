# Troubleshooting

Problems that are not specific to any one device, because they come from how Home Assistant writes
to InfluxDB rather than from the dashboard. Every folder README links here instead of repeating
them.

Start with the one command that answers most of it:

```bash
INFLUX_URL=http://localhost:8086 scripts/check-queries.py <slug>
```

It runs every query in the dashboard against your own database and prints the ones that come back
empty, with the query text. `validate.py` proves a dashboard is well-formed; this proves it has
data.

## Every panel is empty

Home Assistant is not writing to InfluxDB at all, or it is writing under different measurement
names. Check what actually arrived:

```bash
influx -database homeassistant -execute 'SHOW MEASUREMENTS' | grep -i <device>
```

If nothing comes back, the entity is not in the `include:` filter of your `influxdb:` block. If
names come back but they are not the ones in the dashboard, your device has a different name in
Home Assistant — every measurement here is literally an entity ID, so a device called `Salon L510`
produces `light.salon_l510` and a device called `Living Room Lamp` does not. Substitute yours
across `dashboard.json` and `alerts.json` and re-run `check-queries.py`.

## A status tile is blank while the device is plainly fine

**Home Assistant writes a point only when a state changes.** A switch nobody has touched, a filter
percentage that moves once a week, a firmware string: these can go days without a single point.
Grafana renders a stat or bar gauge from the points inside the panel's time range, so a value last
written 34 hours ago does not appear on a 12-hour dashboard.

Dropping `WHERE $timeFilter` is *not* enough — the timestamp has to land inside the window. Every
current-value query in this repository therefore reads:

```sql
SELECT last("value") FROM "sensor.something"
WHERE time > now() - 30d GROUP BY time(1h) fill(previous)
```

`fill(previous)` carries the last known reading forward in hourly buckets up to the present one.
The 30-day lookback and the fixed `1h` bucket deliberately ignore the dashboard's time range:
these tiles answer "what is it right now", not "what did it do in this window".

Two consequences:

- **If you edit one of these panels in the Grafana UI, do not let it re-add `WHERE $timeFilter`.**
  The query builder will offer to, and the tile will go blank again.
- **An entity that has not changed in over 30 days still goes blank.** Widen the lookback if that
  is your case.

## A text tile reads "No data" but the query is healthy

String states — a mode, a firmware version, an error message — are not numbers, and a stat panel's
default **Numeric Fields** selection hides them. Worse, Home Assistant does not even write them to
the `value` field: a non-numeric state goes to `state` and `value` does not exist.

So those targets use the **table** result format with an explicit column name:

```sql
SELECT last("state") AS "Firmware" FROM "sensor.something" WHERE time > now() - 30d
GROUP BY time(1h) fill(previous)
```

and the panel selects exactly those columns, `/^(Mode|Action)$/` rather than `/.*/`. Do not widen
it to `/.*/`: a table result also carries a `Time` column, and `/.*/` renders the timestamp as a
value of its own, printed on top of the real one.

## Which field do I query?

| What Home Assistant is exporting | Field to query |
|---|---|
| Numeric sensor | `value` |
| `switch` / `binary_sensor` | `value` (1 or 0), and `state` as `"on"`/`"off"` |
| Text state (`media_player`, `climate`, `select`, `camera`) | `state` only — **there is no `value`** |
| Numeric attribute (`volume_level`, `brightness`, `percentage`) | its own name |
| Text attribute (`preset_mode`, `hvac_action`) | its own name with `_str` appended |

That last row catches people out: `preset_mode` exists as a field name too, holding whatever
numeric coercion Home Assistant managed, and it is almost never what you want. Query
`preset_mode_str`.

## A series is missing from a chart

Unlike the status tiles, chart series are real time-range queries (`WHERE $timeFilter`), because a
chart is meant to show the selected window. An entity whose reading has not changed inside that
window has no points to draw and no earlier point to carry forward, so its line is simply absent —
not zero, absent.

Widen the range to a period that included activity to confirm the series still works.

## An offline device shows as a gap, not as "offline"

Home Assistant does not write `unavailable` or `unknown` states to InfluxDB. A device that drops
off the network stops producing points, and the chart shows a gap.

This means **you cannot measure availability from the device's own entity**. Where a dashboard here
needs real uptime — the camera fleet is the clear case — it uses a `ping` config entry per host,
which produces a `binary_sensor` that genuinely goes to `off` and therefore writes a point. See
[`dashboards/tapo-camera-fleet/collector/README.md`](../dashboards/tapo-camera-fleet/collector/README.md).

## "Hours per day" bars are blank for older days

Those panels resample the on/off history onto a 5-minute grid before averaging, so that a long off
period and a brief on period are not weighted the same:

```sql
SELECT mean("value") * 24 FROM
  (SELECT last("value") AS "value" FROM "light.x" WHERE $timeFilter
   GROUP BY time(5m) fill(previous))
WHERE $timeFilter GROUP BY time(1d) fill(null)
```

`fill(previous)` cannot reach back beyond the start of the window, so buckets before the first
recorded state change inside the range have nothing to carry forward and come out blank rather
than zero. Widen the range and the earlier days fill in.

The inner `AS "value"` matters: without it InfluxDB names the subquery's column `last`, and the
outer `mean("value")` silently matches nothing.

## Alerts never fire

The rules ship **without a contact point**, so they follow your default notification policy. A
fresh Grafana has no contact points at all, so nothing reaches you until you create one
(Alerting → Contact points) and either make it the default policy's target or pin the rules:

```bash
GRAFANA_ALERT_RECEIVER='My Email' scripts/provision.sh <slug>
```

Check under Alerting → Alert rules that the group's evaluation interval is 60s.

Rule queries carry the same 30-day lookback as the tiles, for the same reason. A 24-hour window
plus `noDataState: OK` means a device sitting in the alerting condition stops producing points,
falls to `NoData`, and quietly resolves — going silent exactly when the problem persists.

## Values freeze for minutes at a time

Several of these integrations poll a vendor cloud rather than the device: Anker, Petkit, Philips,
Fujitsu and Tapo all do. Update latency of a minute or more is expected and is not a dashboard
problem. The dashboards that have a signal-strength or connection panel put it there so you can
tell a slow cloud from a device that has actually left the network.
