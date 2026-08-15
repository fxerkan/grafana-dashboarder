# Grafana Dashboarder

**One place for ready-made, plug-n-play Grafana dashboards.** Every dashboard lives in its own
folder with the queries, the data collector it needs, its alert rules and a README that tells you
exactly which datasource to create. Pick the folder for your hardware, run one script, done.

The point of this repo is consolidation. Dashboards for single-board computers, power stations,
smart-home sensors and self-hosted services tend to end up scattered across gists, forum posts and
one-off repos. Here they share a layout, a naming convention and a single provisioning script — so
adding the fifth dashboard costs you the same five minutes as the first.

---

## Dashboard catalog

| Dashboard | Hardware | Data source | Alerts | Location |
|---|---|---|---|---|
| [**Pironman 5**](dashboards/pironman-5) | SunFounder Pironman 5 case | InfluxDB (`pironman5`) via SunFounder `pm_dashboard` | – | ↗ [separate repo](https://github.com/fxerkan/pironman_grafana_dashboard) |
| [**Raspberry Pi 5 Power**](dashboards/raspberry-pi-5-power) | Raspberry Pi 5 | InfluxDB (`rpi_power`) via the bundled collector | – | in this repo |
| [**Anker Solix C300X**](dashboards/anker-solix-c300x) | Anker Solix C300X power station | InfluxDB (`homeassistant`) via Home Assistant | 2 rules | in this repo |
| [**Dyson Pure Hot+Cool**](dashboards/dyson-pure-hot-cool) | Dyson HP04 purifying fan heater | InfluxDB (`homeassistant`) via Home Assistant | – | in this repo |
| [**Philips Air Performer AMF870**](dashboards/philips-air-performer-amf870) | Philips AMF870/15 purifying fan | InfluxDB (`homeassistant`) via Home Assistant | – | in this repo |
| [**Philips AC2939**](dashboards/philips-air-purifier-ac2939) | Philips Series 2000i air purifier | InfluxDB (`homeassistant`) via Home Assistant | – | in this repo |
| [**Fujitsu Airstage ASYG24KMTE**](dashboards/fujitsu-airstage-asyg24kmte) | Fujitsu Airstage split air conditioner | InfluxDB (`homeassistant`) via Home Assistant | 1 rule | in this repo |
| [**Tapo L510**](dashboards/tapo-l510-bulb) | TP-Link Tapo L510 dimmable bulb | InfluxDB (`homeassistant`) via Home Assistant | 1 rule | in this repo |
| [**Camera Fleet**](dashboards/tapo-camera-fleet) | Tapo + Xiaomi IP cameras | InfluxDB (`homeassistant`) via Home Assistant + `ping` | 5 rules | in this repo |
| [**Samsung UE55MU7000**](dashboards/samsung-tv-ue55mu7000) | Samsung Tizen smart TV | InfluxDB (`homeassistant`) via Home Assistant | – | in this repo |
| [**Google TV Streamer**](dashboards/google-tv-streamer) | Google TV Streamer / Android TV | InfluxDB (`homeassistant`) via Home Assistant | – | in this repo |
| [**Petkit Puramax 2**](dashboards/petkit-puramax-2) | Petkit Puramax 2 litter box | InfluxDB (`homeassistant`) via Home Assistant | 1 rule | in this repo |
| [**Petkit Eversweet Max**](dashboards/petkit-eversweet-max) | Petkit cordless water fountain | InfluxDB (`homeassistant`) via Home Assistant | 1 rule | in this repo |
| [**TP-Link Deco X50**](dashboards/tp-link-deco-x50) | TP-Link Deco X50 mesh Wi-Fi | InfluxDB (`homeassistant`) via Home Assistant | 2 rules | in this repo |

**Ten of these read the same database.** Everything from the Dyson downwards is filled by Home
Assistant's InfluxDB integration writing one measurement per entity, so once that is set up the
marginal cost of the next dashboard is a line in an `include:` filter. The shape of that setup, and
the handful of things about it that trip everyone up, are in
[`docs/troubleshooting.md`](docs/troubleshooting.md).

> **Pironman 5 is intentionally not duplicated here.** It is maintained in its own repository,
> [fxerkan/pironman_grafana_dashboard](https://github.com/fxerkan/pironman_grafana_dashboard), and
> this repo links to it rather than copying the JSON so there is exactly one source of truth. The
> [`dashboards/pironman-5/`](dashboards/pironman-5) folder carries the manifest, the setup notes and
> the links.

Want to add yours? See [CONTRIBUTING.md](CONTRIBUTING.md) — the folder layout is fixed and CI
checks it for you.

### Raspberry Pi 5 Power

[![Raspberry Pi 5 Power dashboard](assets/raspberry-pi-5-power.png)](dashboards/raspberry-pi-5-power)

### Anker Solix C300X

[![Anker Solix C300X dashboard](assets/anker-solix-c300x.png)](dashboards/anker-solix-c300x)

### Pironman 5

[![Pironman 5 Business dashboard](https://raw.githubusercontent.com/fxerkan/pironman_grafana_dashboard/main/assets/business_variables.png)](dashboards/pironman-5)

*Screenshots are of live instances, not mockups.*

---

## Quick start

### 1. Clone

```bash
git clone https://github.com/fxerkan/grafana-dashboarder.git
cd grafana-dashboarder
```

### 2. Read the dashboard's own README

Each folder documents the data it expects, because **a dashboard is only half the story** — the
collector or integration that fills the database is the other half:

* [`dashboards/raspberry-pi-5-power/`](dashboards/raspberry-pi-5-power) — ships a Python collector
  and a systemd unit
* [`dashboards/anker-solix-c300x/`](dashboards/anker-solix-c300x) — expects Home Assistant to be
  writing Solix sensors into InfluxDB
* [`dashboards/tapo-camera-fleet/`](dashboards/tapo-camera-fleet) — ships a script that sets up the
  `ping` entries its availability panels read, because a `generic` camera entity cannot tell you
  whether the camera is alive
* [`dashboards/pironman-5/`](dashboards/pironman-5) — expects SunFounder `pm_dashboard`

### 3. Provision

The provisioning script creates the datasources, imports the dashboards and writes the alert rules
over Grafana's HTTP API. It is idempotent — run it as often as you like.

```bash
# everything
GRAFANA_URL=http://localhost:3000 \
GRAFANA_AUTH='admin:your-password' \
INFLUX_URL=http://localhost:8086 \
  scripts/provision.sh

# or just one dashboard
scripts/provision.sh raspberry-pi-5-power
```

Prefer a service account token over the admin password:

```bash
GRAFANA_TOKEN=glsa_xxxxxxxx scripts/provision.sh
```

<details>
<summary>All provisioning options</summary>

| Variable | Default | Purpose |
|---|---|---|
| `GRAFANA_URL` | `http://localhost:3000` | Grafana base URL |
| `GRAFANA_AUTH` | `admin:admin` | Basic auth, `user:password` |
| `GRAFANA_TOKEN` | – | Service account token; takes precedence over `GRAFANA_AUTH` |
| `INFLUX_URL` | `http://localhost:8086` | URL baked into the datasources it creates |
| `INFLUX_USER` / `INFLUX_PASS` | – | InfluxDB credentials, if your instance requires them |
| `SKIP_DATASOURCES` | – | Set to `1` to leave datasources alone |
| `SKIP_ALERTS` | – | Set to `1` to skip alert rules |
| `GRAFANA_ALERT_RECEIVER` | – | Pin imported alert rules to this contact point instead of the default notification policy |

No credential is ever stored in this repo. Pass them in the environment.

</details>

### Prefer clicking to scripting?

Grafana → **Dashboards → New → Import → Upload JSON file**, then pick the folder's
`dashboard.json`. You will be asked to map the datasource. If your existing InfluxDB datasource has
a different UID than the dashboard expects, rewrite it first:

```bash
# what does it expect?
scripts/retarget-datasource.py dashboards/raspberry-pi-5-power/dashboard.json --list
# rpi-power-influx

# point it at the datasource you already have
scripts/retarget-datasource.py dashboards/raspberry-pi-5-power/dashboard.json \
    --map rpi-power-influx=P1234567890ABCDEF -o /tmp/rpi5.json
```

---

## How a dashboard folder is organized

```
dashboards/<slug>/
├── README.md            # what it shows, what it needs, how to install it
├── manifest.json        # machine-readable: datasources, variants, alerts, plugins
├── dashboard.json       # the dashboard itself (or several variants)
├── alerts.json          # optional Grafana unified-alerting rules
└── collector/           # optional agent that produces the data
```

`manifest.json` is the contract. It declares which datasource UIDs the dashboard needs, which
Grafana plugins must be installed, which folder the dashboard belongs in and which variants exist.
`scripts/provision.sh` reads it, and `scripts/validate.py` enforces that the JSON actually matches
what the manifest promises.

### Variants, for different kinds of users

Where a device warrants it, a dashboard ships in more than one flavour — the convention comes from
the Pironman 5 dashboards:

| Variant | For |
|---|---|
| **Simple** | Read-only sensor readings. Nothing to configure, nothing to break. |
| **Advanced** | Variables, drill-down panels, log panels, REST-API control buttons. |
| **Business** | Advanced plus [Business Variable](https://grafana.com/grafana/plugins/volkovlabs-variable-panel/) sliders and dropdowns — the friendliest option on a phone or tablet. |

Dashboards with a single variant just ship `dashboard.json`. See
[`docs/conventions.md`](docs/conventions.md) for the full rules.

---

## Requirements

* **Grafana 10 or newer** (11.x recommended — the alert rules use unified alerting)
* **InfluxDB 1.8+** with the **InfluxQL** query language. Every dashboard here queries InfluxQL,
  not Flux — see [`docs/datasources.md`](docs/datasources.md) if you are on InfluxDB 2.x/3.x
* Per-dashboard extras (a collector, a Home Assistant integration, a Grafana plugin) are listed in
  each folder's README and in its `manifest.json`

---

## Validate before you import

```bash
python3 scripts/validate.py
```

Checks every folder: manifests parse, dashboard UIDs and titles match the manifest, no stray
numeric `id` that would collide on import, and no dashboard or alert rule references a datasource
the manifest forgot to declare. CI runs this on every push.

That proves a dashboard is well-formed. To prove it has **data** — the other half of the claim, and
the half that actually goes wrong — run every query in it against your own database:

```bash
INFLUX_URL=http://localhost:8086 scripts/check-queries.py anker-solix-c300x
```

It prints the panels that come back empty, with the query text, which is normally an entity missing
from the Home Assistant export filter or a device renamed since. Run it after provisioning; a clean
import and a populated dashboard are very different claims.

---

## Documentation

* [Getting started](docs/getting-started.md) — Grafana + InfluxDB from zero, including Docker
* [Datasources](docs/datasources.md) — UIDs used here, InfluxQL vs Flux, retention policies
* [Troubleshooting](docs/troubleshooting.md) — why a tile is blank, which field to query, and the
  rest of what Home Assistant's InfluxDB export does not tell you
* [Conventions](docs/conventions.md) — folder layout, naming, panel and colour rules
* [Contributing](CONTRIBUTING.md) — how to add your dashboard

---

## Related projects

* [fxerkan/pironman_grafana_dashboard](https://github.com/fxerkan/pironman_grafana_dashboard) — the
  Pironman 5 dashboards, referenced from here
* [SunFounder pm_dashboard](https://github.com/sunfounder/pm_dashboard) — data source behind the
  Pironman dashboards
* [thomluther/anker-solix-api](https://github.com/thomluther/anker-solix-api) — the API library
  behind the Home Assistant Anker Solix integration

## License

[MIT](LICENSE) — use them, fork them, ship them.
