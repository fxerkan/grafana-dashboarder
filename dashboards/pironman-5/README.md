# Pironman 5

![Pironman 5 Business dashboard](https://raw.githubusercontent.com/fxerkan/pironman_grafana_dashboard/main/assets/business_variables.png)

> **This dashboard lives in its own repository:**
> ### → [github.com/fxerkan/pironman_grafana_dashboard](https://github.com/fxerkan/pironman_grafana_dashboard)

The Pironman 5 dashboards are **not duplicated here**. They are maintained separately and released
from that repo, and copying the JSON into Grafana Dashboarder would mean two versions drifting
apart. This folder holds the catalog entry, the manifest and the setup notes; the JSON files stay
where they are maintained.

A visual, resource-efficient Grafana alternative to SunFounder's
[`pm_dashboard_www`](https://github.com/sunfounder/pm_dashboard_www) web app, reading the same
sensor data that [`pm_dashboard`](https://github.com/sunfounder/pm_dashboard) writes to InfluxDB —
and a working option when `pm_dashboard_www` starts returning empty panels or 404s on
`/api/v1.0/get-data`.

| | |
|---|---|
| **Datasource** | InfluxDB, InfluxQL, database `pironman5`, measurement `history` |
| **Produced by** | SunFounder `pm_dashboard` |
| **Variants** | Simple · Advanced · Business |

## The three variants

| Variant | Who it is for | Download |
|---|---|---|
| **Simple** | Just the sensor readings — temperature, fan, CPU, memory, network, storage. Nothing to configure. | [JSON](https://github.com/fxerkan/pironman_grafana_dashboard/blob/main/Pironman%205%20Dashboard%20(Simple).json) |
| **Advanced** | Everything in Simple, plus variables, a log panel, and **control** of the Pironman itself over its REST API — OLED on/off, sleep timeout and rotation, RGB style/speed/brightness/colour, fan mode. | [JSON](https://github.com/fxerkan/pironman_grafana_dashboard/blob/main/Pironman%205%20Dashboard%20(Advanced).json) |
| **Business** | Advanced, with the [Business Variable](https://grafana.com/grafana/plugins/volkovlabs-variable-panel/) panel plugin replacing the variable bar with sliders and dropdowns. The friendliest of the three on a phone or tablet. | [JSON](https://github.com/fxerkan/pironman_grafana_dashboard/blob/main/Pironman%205%20Dashboard%20(Business).json) |

**Simple**

![Pironman 5 Simple dashboard](https://raw.githubusercontent.com/fxerkan/pironman_grafana_dashboard/main/assets/simple.png)

**Advanced**

![Pironman 5 Advanced dashboard](https://raw.githubusercontent.com/fxerkan/pironman_grafana_dashboard/main/assets/advanced.png)

This Simple / Advanced / Business split is where the
[variant convention](../../docs/conventions.md) used across Grafana Dashboarder comes from.

## Setup, in short

Full instructions, screenshots and the REST API reference are in the
[upstream README](https://github.com/fxerkan/pironman_grafana_dashboard#readme). The outline:

1. **InfluxDB** — `pm_dashboard` writes to database `pironman5`. Create a dedicated user rather
   than querying as admin:
   ```bash
   influx -execute "CREATE USER \"pironman\" WITH PASSWORD 'a-strong-password' WITH ALL PRIVILEGES"
   ```
2. **Grafana datasource** — type InfluxDB, query language **InfluxQL**, URL
   `http://<pi-address>:8086`, database `pironman5`, name `pironman_influxdb`.
3. **Import** the variant you want through Dashboards → New → Import → Upload JSON file, and map
   the datasource.
4. **For the Business variant**, install the Business Variable plugin first:
   ```bash
   grafana-cli plugins install volkovlabs-variable-panel
   ```
5. **Apply the recommended InfluxDB retention policy** — see the
   [forum thread](https://forum.sunfounder.com/t/pironman-5-dashboard-empty/1218/51). `pm_dashboard`
   writes frequently and, left alone, the database grows until queries crawl. This is the single
   most useful step for keeping the dashboard fast.

`scripts/provision.sh` skips this folder: it has no local `dashboard.json` to import. Import these
three through the Grafana UI, or clone the upstream repo and point the script at it.

## Why keep it separate?

Because it already has an audience, its own issue tracker and its own screenshots. Grafana
Dashboarder is a consolidation layer, not an archive — where a dashboard is well maintained
elsewhere, the right move is to link it, describe it in the catalog with the same detail as
everything else, and keep one source of truth. Other dashboards may be referenced the same way; see
the `external` block in [`manifest.json`](manifest.json).
