# Getting started

If you already run Grafana and InfluxDB, skip to [Import a dashboard](#import-a-dashboard).

## The stack

Every dashboard in this repo follows the same shape:

```
device / sensor  →  collector or integration  →  InfluxDB  →  Grafana dashboard
```

Grafana never talks to your hardware. Something writes measurements into InfluxDB, and the
dashboard reads them back. When panels are empty, the problem is almost always in the first two
arrows — check the database has data before you debug the dashboard.

## InfluxDB and Grafana with Docker

```yaml
# docker-compose.yml
services:
  influxdb:
    image: influxdb:1.8
    container_name: influxdb
    restart: unless-stopped
    ports:
      - "8086:8086"
    volumes:
      - ./influxdb:/var/lib/influxdb
    environment:
      INFLUXDB_DB: rpi_power
      INFLUXDB_HTTP_AUTH_ENABLED: "false"   # enable this once you are past setup

  grafana:
    image: grafana/grafana:latest
    container_name: grafana
    restart: unless-stopped
    ports:
      - "3000:3000"
    volumes:
      - ./grafana:/var/lib/grafana
    environment:
      GF_SECURITY_ADMIN_PASSWORD: change-me
    depends_on:
      - influxdb
```

```bash
docker compose up -d
```

Grafana is then on <http://localhost:3000> (`admin` / whatever you set above).

**InfluxDB 1.8 is deliberate.** Every dashboard here queries **InfluxQL**. See
[datasources.md](datasources.md) if you are on 2.x or 3.x.

### Creating databases

```bash
docker exec -it influxdb influx -execute 'CREATE DATABASE rpi_power'
docker exec -it influxdb influx -execute 'CREATE DATABASE homeassistant'
docker exec -it influxdb influx -execute 'SHOW DATABASES'
```

### About that URL

If Grafana runs in a container, `localhost` inside it means *the Grafana container*, not your host.
Use the compose service name (`http://influxdb:8086`) when they share a network, or the host's LAN
IP otherwise. This is the most common reason a datasource health check fails.

## Set up the data source for your device

Follow the README in the dashboard's folder — it is specific to that hardware:

* [Raspberry Pi 5 Power](../dashboards/raspberry-pi-5-power/README.md) — install the collector on
  the Pi
* [Anker Solix C300X](../dashboards/anker-solix-c300x/README.md) — connect Home Assistant to
  InfluxDB
* [Pironman 5](../dashboards/pironman-5/README.md) — SunFounder `pm_dashboard` already writes to
  InfluxDB

Confirm data is arriving before going further:

```bash
docker exec -it influxdb influx -database rpi_power -execute 'SELECT last(total_w) FROM rpi_power'
```

## Import a dashboard

### Scripted

```bash
GRAFANA_URL=http://localhost:3000 \
GRAFANA_AUTH='admin:change-me' \
INFLUX_URL=http://influxdb:8086 \
  scripts/provision.sh
```

Creates datasources, folders, dashboards and alert rules. Idempotent — safe to re-run after you
pull an update. Note `INFLUX_URL` is the URL **Grafana** will use to reach InfluxDB, per the
warning above.

Prefer a service account token to the admin password:
Administration → Users and access → Service accounts → Add service account → **Editor** role → Add
service account token.

```bash
GRAFANA_TOKEN=glsa_xxxxxxxxxxxx scripts/provision.sh
```

### By hand

1. Create the InfluxDB datasource: Connections → Data sources → Add → InfluxDB. Set query language
   **InfluxQL**, the URL, and the database name. Give it the UID the dashboard expects — the
   `Datasource UID` row in the folder's README — or [retarget the dashboard](#retargeting) instead.
2. Dashboards → New → Import → Upload JSON file → pick `dashboard.json`.
3. Map the datasource when prompted, and choose a folder.

### Retargeting

Already have an InfluxDB datasource with a Grafana-generated UID? Rewrite the dashboard rather than
creating a second datasource pointing at the same server:

```bash
scripts/retarget-datasource.py dashboards/raspberry-pi-5-power/dashboard.json --list
scripts/retarget-datasource.py dashboards/raspberry-pi-5-power/dashboard.json \
    --map rpi-power-influx=P1234567890ABCDEF -o /tmp/rpi5.json
```

Find the UID in the datasource's URL: `/connections/datasources/edit/<uid>`.

## Alerts

Dashboards that ship `alerts.json` use Grafana **unified alerting** (Grafana 9+). The rules carry no
contact point, so they follow your default notification policy — and a fresh Grafana has **no
contact points at all**, meaning nothing reaches you until you make one under Alerting → Contact
points. Either point the default policy at it, or pin the rules to it directly:

```bash
GRAFANA_ALERT_RECEIVER='My Email' scripts/provision.sh
```

The rules are written with provenance disabled, so you can edit thresholds in the UI without
Grafana locking them as file-provisioned.

## When it does not work

| Symptom | Where to look |
|---|---|
| "No data" in every panel | Is anything in the database? `SELECT * FROM <measurement> LIMIT 5` |
| Datasource health check fails | The Grafana→InfluxDB URL, [see above](#about-that-url) |
| Panels render but values are wrong | Query language must be InfluxQL, not Flux |
| Import complains the dashboard exists | Import with **Overwrite**, or change the UID |
| Alert rules import but never fire | Group evaluation interval, and the contact point |

Still stuck? Open an issue with your Grafana version, InfluxDB version and the output of the
relevant `SELECT`.
