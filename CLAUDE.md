# CLAUDE.md

Guidance for Claude Code (claude.ai/code) when working in this repository.

## What this repo is

A consolidated collection of ready-made Grafana dashboards, one folder per device or service. It is
**not** an application — there is no build, no test suite, no runtime. The deliverables are JSON
dashboards, the collectors that fill them with data, and documentation good enough that a stranger
can get one running on the first try.

Judge changes by that last standard. A dashboard nobody can reproduce the data for is not a
contribution.

## Layout

```
dashboards/<slug>/       one folder per device: README, manifest, dashboard JSON, alerts, collector
scripts/provision.sh     imports datasources/dashboards/alerts over the Grafana HTTP API
scripts/validate.py      consistency gate, run by CI
scripts/retarget-datasource.py   rewrite datasource UIDs in a dashboard
docs/                    getting-started, datasources, conventions
```

`dashboards/<slug>/manifest.json` is the contract that ties it together: it declares the datasource
UIDs, variants, plugins, Grafana folder and alert file. `provision.sh` reads it; `validate.py`
enforces that the JSON matches what it promises. **When you change a dashboard, change its manifest
in the same commit.**

Read [`docs/conventions.md`](docs/conventions.md) before adding or restructuring anything — it is
the normative reference and this file will not repeat it.

## Always do this before committing

```bash
python3 scripts/validate.py
```

It checks manifests parse, UIDs and titles match, no stray numeric `id`, and no dashboard or alert
rule references an undeclared datasource. CI runs the same command; there is nothing else CI runs.

If you touched queries, also run the one that proves the dashboard has **data**, which is a
different claim and the one that actually goes wrong:

```bash
INFLUX_URL=http://<host>:8086 python3 scripts/check-queries.py <slug>
```

It executes every query in the committed JSON against a real InfluxDB and prints the panels that
come back empty. CI cannot run it — there is no database — so it is on you.

## Rules specific to this repo

**Never commit a credential, hostname, IP address or personal identifier.** Grafana exports and
provisioning scripts routinely carry them. Check the diff — this repo is public. `provision.sh`
takes every secret from the environment (`GRAFANA_AUTH`, `GRAFANA_TOKEN`, `INFLUX_PASS`) and must
keep doing so. Example IP addresses come from the documentation range `192.0.2.0/24`, never from a
real network.

**Device identifiers that a query cannot do without get a placeholder, not the real value.**
Home Assistant measurements *are* entity IDs, so a dashboard has to name the device — and the
Fujitsu integration names entities after the unit's MAC. Those ship as placeholders
(`aabbccddeeff`), mapped to the real value in the gitignored `_credentials/substitutions.env`,
which `provision.sh` and `check-queries.py` both apply. Do not "fix" a dashboard by pasting a real
MAC or a household's room names into the committed JSON.

**Format dashboard JSON.** Two-space indent, trailing newline. Grafana exports one long line, which
turns every diff into a wall of noise:

```bash
python3 -m json.tool --indent 2 export.json > dashboards/<slug>/dashboard.json
```

**Strip `id`, `version` and `iteration`** from exported dashboards. A leftover numeric `id`
collides with an unrelated dashboard on the importer's instance. Keep `uid` stable — changing it
orphans every existing copy.

**Datasources are referenced by UID, never by name**, and every UID a JSON file mentions must be
declared in the manifest.

**Queries are InfluxQL, not Flux.** Deliberate: it is what InfluxDB 1.x, Home Assistant and
`pm_dashboard` speak, and it is much lighter on a Raspberry Pi.

**Do not duplicate a dashboard maintained elsewhere.** Pironman 5 lives in
<https://github.com/fxerkan/pironman_grafana_dashboard> and is linked, not copied — see
`dashboards/pironman-5/`. If asked to "add the Pironman dashboards here", the answer is the link
and a full README, not the JSON.

**Collectors stay dependency-free.** Python 3.9+ standard library only. They run on Raspberry Pis
where `pip install` is friction and a broken venv is a dead dashboard.

## When adding a dashboard

Folder, `manifest.json`, formatted `dashboard.json`, a README following the shape of
`dashboards/anker-solix-c300x/README.md` (facts table → panel table → install → troubleshooting),
the collector if the data does not already exist somewhere standard, a row in the root README's
catalog table, and a passing `validate.py`.

## Testing changes for real

There is no unit test that proves a dashboard works. To actually verify one:

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:...' \
  scripts/provision.sh <slug>
```

then open it and confirm the panels have data. Say plainly in the PR or report whether you did
this or only ran the validator — they are very different claims.

## Writing style

English, in documentation and code comments both. Concrete over promotional: say what a panel
shows, what a metric excludes, and what to do when it is empty. The troubleshooting sections are
the most-read part of these READMEs — write them as if the reader is already frustrated.
