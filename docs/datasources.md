# Datasources

Dashboards reference datasources by **UID**, not by name. A dashboard exported from one Grafana and
imported into another only works unchanged when the UID matches — so this repo pins a stable,
readable UID per datasource and documents it.

## UIDs used in this repo

| UID | Name | Type | Database | Used by |
|---|---|---|---|---|
| `rpi-power-influx` | InfluxDB - rpi_power | InfluxDB / InfluxQL | `rpi_power` | Raspberry Pi 5 Power; optional row of Anker Solix C300X |
| `ha-influx` | InfluxDB - homeassistant | InfluxDB / InfluxQL | `homeassistant` | every Home Assistant dashboard: Anker Solix C300X, Dyson, both Philips purifiers, Fujitsu Airstage, Tapo L510, the camera fleet, Samsung TV, Google TV Streamer, both Petkit devices, Deco X50 |
| `pironman_influxdb` | pironman_influxdb | InfluxDB / InfluxQL | `pironman5` | Pironman 5 (external repo) |

`scripts/provision.sh` creates these from each folder's `manifest.json`. Datasources that already
exist under the same UID are updated in place, not duplicated.

## What `ha-influx` actually contains

Ten dashboards here read one database, so it is worth being precise about its shape. The Home
Assistant InfluxDB integration is configured with `measurement_attr: entity_id`, which makes
**every entity its own measurement** — `sensor.dyson_pure_hot_cool_pm_2_5` is a measurement name,
not a tag value. Every query in this repository assumes that. With the default
`default_measurement` arrangement instead, the entity ends up as a tag and none of these queries
match anything.

Fields inside a measurement follow rules that are not documented anywhere obvious:

| What is being exported | Field to query |
|---|---|
| Numeric sensor | `value` |
| `switch` / `binary_sensor` | `value` (1 or 0), plus `state` as `"on"`/`"off"` |
| Text state (`media_player`, `climate`, `select`, `camera`) | `state` only — **there is no `value`** |
| Numeric attribute (`volume_level`, `brightness`, `percentage`) | its own name |
| Text attribute (`preset_mode`, `hvac_action`) | its own name with `_str` appended |

Two consequences worth knowing before you write a query against this database: a text-state entity
queried as `last("value")` returns nothing at all rather than an error, and `preset_mode` exists as
a field alongside `preset_mode_str` holding whatever numeric coercion Home Assistant managed —
almost never what you want. [`troubleshooting.md`](troubleshooting.md) has the rest.

## Two ways to make the UIDs line up

**Create the datasource with the expected UID.** Grafana lets you set the UID when creating a
datasource over the API — this is what `provision.sh` does. In the UI you cannot choose the UID, so
this route means using the API or a provisioning YAML file.

**Or rewrite the dashboard.** If you already have an InfluxDB datasource, point the dashboard at it:

```bash
scripts/retarget-datasource.py dashboards/anker-solix-c300x/dashboard.json --list
# ha-influx
# rpi-power-influx

scripts/retarget-datasource.py dashboards/anker-solix-c300x/dashboard.json \
    --map ha-influx=PDEE91DDB90597936 --in-place
```

The UID of an existing datasource is in its edit URL:
`/connections/datasources/edit/PDEE91DDB90597936`.

## Grafana file provisioning

To manage datasources as files instead, drop this in `/etc/grafana/provisioning/datasources/`:

```yaml
apiVersion: 1
datasources:
  - name: InfluxDB - rpi_power
    uid: rpi-power-influx
    type: influxdb
    access: proxy
    url: http://influxdb:8086
    database: rpi_power
    jsonData:
      version: InfluxQL
      dbName: rpi_power
      httpMode: GET
      timeInterval: 10s

  - name: InfluxDB - homeassistant
    uid: ha-influx
    type: influxdb
    access: proxy
    url: http://influxdb:8086
    database: homeassistant
    jsonData:
      version: InfluxQL
      dbName: homeassistant
      httpMode: GET
      timeInterval: 10s
```

File-provisioned datasources are read-only in the UI. Run `provision.sh` with
`SKIP_DATASOURCES=1` if you manage them this way.

## InfluxQL, not Flux

Every query here is **InfluxQL**:

```sql
SELECT mean("total_w") FROM "rpi_power" WHERE $timeFilter GROUP BY time($__interval) fill(previous)
```

That is a deliberate choice: InfluxQL is what InfluxDB 1.x speaks natively, it is what Home
Assistant's InfluxDB integration and SunFounder's `pm_dashboard` write against, and it is markedly
lighter on a Raspberry Pi than the Flux runtime.

**On InfluxDB 2.x** you can still use these dashboards: enable the 1.x compatibility API, map a
database/retention-policy pair to your bucket with `influx v1 dbrp create`, and configure the
Grafana datasource with query language InfluxQL. Authenticate with a token as
`username:token-value`, or create a v1 auth with `influx v1 auth create`.

**On InfluxDB 3.x** the 1.x write and query APIs are supported, but the details differ enough by
edition that no single recipe fits. Check your edition's compatibility documentation.

**Other TSDBs.** Prometheus, VictoriaMetrics and TimescaleDB all work in principle, but the queries
would have to be rewritten wholesale — a port is a new dashboard variant, not a datasource swap.
[Contributions welcome](../CONTRIBUTING.md).

## Retention: do this before your database gets large

A 10-second sample interval is roughly 8,640 points per field per day. Left unbounded on a Pi, this
is what eventually makes dashboards slow.

```sql
-- keep raw samples for 90 days
CREATE RETENTION POLICY "raw" ON "rpi_power" DURATION 90d REPLICATION 1 DEFAULT

-- and keep a 5-minute rollup for two years
CREATE RETENTION POLICY "long" ON "rpi_power" DURATION 730d REPLICATION 1

CREATE CONTINUOUS QUERY "cq_power_5m" ON "rpi_power"
BEGIN
  SELECT mean(*) INTO "rpi_power"."long".:MEASUREMENT
  FROM "rpi_power"."raw"./.*/
  GROUP BY time(5m), *
END
```

Panels querying long ranges can then be pointed at the `long` policy. The Pironman dashboards have
a [well-documented retention setup](https://forum.sunfounder.com/t/pironman-5-dashboard-empty/1218/51)
worth reading — it applies to any of these.

## Credentials

Nothing in this repo contains a credential, and nothing should. Pass them to `provision.sh` in the
environment:

```bash
GRAFANA_TOKEN=glsa_xxxx INFLUX_USER=grafana INFLUX_PASS='...' scripts/provision.sh
```

`INFLUX_PASS` is sent as `secureJsonData`, so Grafana stores it encrypted and never returns it over
the API. If you enable InfluxDB authentication, give Grafana a **read-only** user — the dashboards
never write.
