# Conventions

Rules that make every folder here look and behave the same. `scripts/validate.py` enforces the
mechanical ones; the rest are review guidance.

## Folder layout

```
dashboards/<slug>/
├── README.md            required
├── manifest.json        required
├── dashboard.json       the dashboard, or <variant>.json per variant
├── alerts.json          optional
├── collector/           optional: agent, systemd unit, container recipe
└── assets/              optional: screenshots referenced by the README
```

`<slug>` is lowercase, hyphenated, and describes the **hardware or service**, not the metric:
`anker-solix-c300x`, not `battery-dashboard`. It must equal `manifest.json`'s `slug`.

## manifest.json

The contract between a folder, the provisioning script and the catalog.

```jsonc
{
  "slug": "anker-solix-c300x",           // == folder name
  "name": "Anker Solix C300X",           // display name, used in the catalog
  "summary": "One sentence: what it shows and where the data comes from.",
  "hardware": ["Anker Solix C300X"],     // models known to work
  "tags": ["anker", "battery"],
  "folderUid": "gd-anker",               // Grafana folder to import into
  "folderTitle": "Anker",
  "grafanaMinVersion": "10.0.0",
  "plugins": [],                         // Grafana plugins that must be installed
  "datasources": [                       // every UID the JSON references
    { "uid": "ha-influx", "name": "InfluxDB - homeassistant", "type": "influxdb",
      "queryLanguage": "InfluxQL", "database": "homeassistant",
      "measurement": "sensor.solix_c300x_*", "producedBy": "Home Assistant" }
  ],
  "variants": [
    { "id": "default", "title": "Anker Solix C300X - Power Station",
      "audience": "everyone", "file": "dashboard.json", "dashboardUid": "anker-c300x" }
  ],
  "alerts": { "file": "alerts.json", "intervalSeconds": 60, "rules": ["..."] }
}
```

Two rules the validator will not let you break:

* **Every datasource UID appearing in a dashboard or alert rule must be declared** in
  `datasources`. Undeclared UIDs are how a dashboard silently fails to import.
* **`dashboardUid` and `title` must match the JSON.** They are what the catalog advertises.

Mark a datasource `"optional": true` when only some panels need it, and say in `usedBy` which ones —
so a user can delete that row and still be fine.

### Dashboards maintained elsewhere

Add an `external` block and give variants a `url` instead of a `file`:

```jsonc
"external": {
  "repository": "https://github.com/fxerkan/pironman_grafana_dashboard",
  "reason": "Maintained in its own repository; linked rather than duplicated."
}
```

The folder still needs a full README. A catalog entry that just says "see over there" is not a
catalog entry — describe the dashboard here with the same detail as any other, and link out for the
JSON. See [`dashboards/pironman-5/`](../dashboards/pironman-5).

## Variants

Ship more than one variant only when the difference is real. The names come from the Pironman 5
dashboards:

| `id` | For |
|---|---|
| `simple` | Read-only sensor readings. No variables, no plugins, nothing to configure. |
| `advanced` | Variables, drill-downs, log panels, control buttons. Assumes some Grafana comfort. |
| `business` | `advanced` plus the [Business Variable](https://grafana.com/grafana/plugins/volkovlabs-variable-panel/) panel for touch-friendly sliders and dropdowns. |
| `default` | The only variant. Do not add the others just to have them. |

Every non-`default` variant is a separate file — `simple.json`, `advanced.json`, `business.json` —
with its own dashboard UID.

## Dashboard JSON hygiene

* **Strip `id`, `version` and `iteration`** before committing. A leftover numeric `id` collides
  with whatever holds it on the importer's instance. The validator rejects `id`.
* **Set a stable, readable `uid`**: `rpi5-power`, `anker-c300x`.
* **Reference datasources by UID**, as `{"type": "influxdb", "uid": "..."}` — never by name.
* **Pick a sensible default time range and refresh.** Fast-moving metrics: `now-6h` / 10s. Slow
  ones: `now-12h` or `now-24h` / 30s+. A 5-second refresh on a Pi costs more than it shows.
* **Set units and decimals on every panel.** `watt`, `celsius`, `percent`, `watth`. An unlabelled
  number is a bug report waiting to happen.
* **Commit formatted JSON** — two-space indent, trailing newline:
  ```bash
  python3 -m json.tool --indent 2 dashboard.json > tmp && mv tmp dashboard.json
  ```
  Grafana's exported JSON is one long line, which makes every diff useless.
* **No credential, hostname, IP or personal identifier.** Grafana exports sometimes carry these;
  check before committing.

## Panels

* Thresholds carry the meaning: green normal, amber attention, red act now. Do not use red for a
  value that is merely high.
* Say what a metric excludes when it is not obvious. The Pi 5 collector measures board rails only —
  the README says so, in the panel description too.
* Titles are what the user calls the thing ("State of Charge"), not the field name
  (`solix_soc_pct`).
* Group related panels into rows and collapse the optional ones.

## Alert rules

**Alert only on faults.** A rule earns its place if it means a device has stopped doing the job it
exists for: offline, overheating, reporting an error code, out of the consumable it cannot run
without. Air quality crossing a guideline, a filter at 9% life, a weak Wi-Fi reading, a room not
reaching setpoint — these are dashboard readings, not notifications. They are true most of the
time, they resolve and re-fire on their own, and a phone that buzzes for them gets ignored when
something real breaks. If you want a rule for one of them, put the number on a panel and colour it.

* Severity is `critical` or the rule does not ship. `warning` and `info` rules go to the same
  inbox as everything else, so in practice they are just noise with a label on it.
* `alerts.json` is a JSON array of unified-alerting rules, in the shape the
  `/api/v1/provisioning/alert-rules` endpoint accepts.
* Rule UIDs are readable and prefixed by device: `anker-soc-low-20`.
* Set `folderUID` to the manifest's `folderUid` — the validator checks this.
* Set `__dashboardUid__` and `__panelId__` in `annotations`, so a notification links to the panel
  that fired it.
* Give every rule a `for` long enough to cover several consecutive bad evaluations — 10 minutes at
  the 60s group interval is ten of them, and 20-30 minutes for anything that can flap. Instant
  rules on polled cloud APIs fire on a single dropped sample.
* Thresholds ship conservative. The user tightens them; you do not get to guess their tolerance.
* **Omit `notification_settings`.** Rules then follow the user's default notification policy;
  hardcoding a receiver makes the whole file fail to import if that contact point does not exist,
  and a fresh Grafana has none. `provision.sh` can pin one with `GRAFANA_ALERT_RECEIVER`.

## Grafana folders

**Group by who made the thing, not by what the dashboard measures.** The folder name is the
vendor, product family or application — `Anker`, `RaspberryPi`, `Synology` — so that someone
who owns the hardware finds its dashboard by looking for the name on the box. Theme folders
like `Power Monitoring` seem tidy until a vendor's dashboards are scattered across three of
them and none of the names are the one the reader had in mind.

A folder holds every dashboard for that vendor, so a second Anker device joins `Anker` rather
than starting a folder of its own. `folderUid` is `gd-` plus the folder title, lowercased and
hyphenated; `folderTitle` is what the reader sees.

## Naming

| Thing | Convention | Example |
|---|---|---|
| Folder / slug | lowercase, hyphenated, hardware name | `raspberry-pi-5-power` |
| Dashboard UID | short, hyphenated, stable | `rpi5-power` |
| Datasource UID | `<domain>-influx` | `ha-influx` |
| Grafana folder UID | `gd-<vendor>`, see below | `gd-anker` |
| Alert rule UID | `<device>-<condition>` | `anker-temp-critical` |
| Measurement | whatever the producer writes | `rpi_power` |

## Documentation

Every folder README opens with a one-paragraph description and a facts table (dashboard UID,
datasource UIDs, default range, alerts), then: panel table, install steps, troubleshooting. Write
the install steps in the order someone actually does them — database, collector, dashboard — and
include the command that verifies each step worked.

## Before you open a PR

```bash
python3 scripts/validate.py
```
