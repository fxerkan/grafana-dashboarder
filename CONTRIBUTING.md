# Contributing

Dashboards for new hardware are the most useful thing you can add. Fixes to existing ones are just
as welcome.

## Adding a dashboard

1. **Create the folder.** `dashboards/<slug>/`, where the slug names the hardware —
   `anker-solix-c800`, `synology-ds923`, `ups-eaton-3s`.

2. **Export from Grafana** (Dashboard settings → JSON Model, or Share → Export) and clean it up:

   ```bash
   python3 -m json.tool --indent 2 raw-export.json > dashboards/<slug>/dashboard.json
   ```

   Then remove `id`, `version` and `iteration`, give it a short readable `uid`, and check that no
   hostname, IP, credential or personal identifier survived the export. Grafana exports sometimes
   carry them.

3. **Write `manifest.json`.** Declare **every** datasource UID your JSON references — the validator
   will not accept undeclared ones. Copy an existing manifest and edit it; the fields are documented
   in [`docs/conventions.md`](docs/conventions.md).

4. **Write `README.md`.** The single most valuable part of the contribution. It must answer:
   * What does it show? A table of panels.
   * Where does the data come from, and how do I get it there? The collector, integration or
     exporter, with actual commands.
   * How do I verify each step worked?
   * What goes wrong, and what does that mean?

   Copy the structure from [`dashboards/anker-solix-c300x/README.md`](dashboards/anker-solix-c300x/README.md).

5. **Include the collector**, if the data does not already exist somewhere standard. A dashboard
   nobody can fill is not usable. Put it in `collector/` with a systemd unit or compose file.

6. **Validate, then open a PR:**

   ```bash
   python3 scripts/validate.py
   ```

7. **Add the row** to the catalog table in the root [`README.md`](README.md).

### If your dashboard already lives in its own repo

Link it instead of copying it — that is what [`dashboards/pironman-5/`](dashboards/pironman-5) does.
Create the folder with a manifest carrying an `external` block, variants with `url` instead of
`file`, and a README that describes the dashboard properly and then points at the source. One
source of truth beats two copies drifting apart.

## Changing an existing dashboard

Say which Grafana and InfluxDB versions you tested against, and attach a before/after screenshot for
anything visual. Keep the dashboard `uid` stable — changing it orphans everyone's existing copy on
re-import.

## Reporting a problem

Include:

* Grafana version, InfluxDB version, platform
* Which dashboard folder
* What you see, and what you expected
* The output of a `SELECT` against the measurement the broken panel uses — that separates "the
  dashboard is wrong" from "the data is not there", which is the first thing anyone will ask

## Style

* Documentation and code comments in English.
* Two-space indent and a trailing newline in JSON; Grafana's single-line export makes diffs
  unreadable.
* Scripts are POSIX-ish bash or Python 3.9+ standard library. No new runtime dependency without a
  good reason — a lot of these run on a Raspberry Pi.
* Never commit a credential. `provision.sh` takes them from the environment; keep it that way.

## License

Contributions are made under the repository's [MIT license](LICENSE).
