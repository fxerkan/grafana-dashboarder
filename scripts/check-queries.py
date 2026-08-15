#!/usr/bin/env python3
"""Run every InfluxQL query in a dashboard and report which panels come back empty.

`validate.py` proves a dashboard is well-formed. This proves it has data - the
other half of the claim, and the one that actually goes wrong: a measurement
renamed in Home Assistant, a field that is `state` rather than `value`, an entity
that was never added to the InfluxDB export filter.

    scripts/check-queries.py dyson-pure-hot-cool
    scripts/check-queries.py                       # every folder
    INFLUX_URL=http://pi:8086 scripts/check-queries.py

Each query runs against the database its own datasource declares in `manifest.json`, so a
whole-repo run covers folders reading different databases without any flags.

Exits non-zero if any query returns no series, so it works as a smoke test after
provisioning. Queries are read straight from the committed JSON, with Grafana's
macros substituted the way Grafana would substitute them.
"""

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.parse
import urllib.request

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DASHBOARD_DIR = REPO_ROOT / "dashboards"
SUBST_FILE = pathlib.Path(os.environ.get(
    "SUBSTITUTIONS_FILE", REPO_ROOT / "_credentials" / "substitutions.env"))

INFLUX_URL = os.environ.get("INFLUX_URL", "http://localhost:8086")
INFLUX_USER = os.environ.get("INFLUX_USER", "")
INFLUX_PASS = os.environ.get("INFLUX_PASS", "")

# Grafana expands these server-side; InfluxDB has never heard of them.
MACROS = {
    "$timeFilter": "time > now() - {range}",
    "$__interval": "{interval}",
    "$__range": "{range}",
}


def expand(query, range_="24h", interval="5m"):
    q = query.replace("$timeFilter", MACROS["$timeFilter"].format(range=range_))
    q = q.replace("$__interval", interval)
    q = q.replace("$__range", range_)
    # Template variables cannot be resolved without Grafana; try the default.
    q = re.sub(r"\$\{?\w+(:\w+)?\}?", "1", q)
    return q


def influx(db, query):
    params = urllib.parse.urlencode({"db": db, "q": query, "epoch": "s"})
    url = f"{INFLUX_URL}/query?{params}"
    req = urllib.request.Request(url)
    if INFLUX_USER:
        import base64
        token = base64.b64encode(f"{INFLUX_USER}:{INFLUX_PASS}".encode()).decode()
        req.add_header("Authorization", f"Basic {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def load_dashboard(path):
    """Read a dashboard, applying the same placeholder map provision.sh applies.

    Without this the checker would test the committed placeholders rather than the
    measurements your Grafana was actually given, and report every panel as empty.
    """
    text = path.read_text(encoding="utf-8")
    if SUBST_FILE.exists():
        for line in SUBST_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            placeholder, value = line.split("=", 1)
            text = text.replace(placeholder.strip(), value.strip())
    return json.loads(text)


def walk_panels(panels):
    for panel in panels:
        yield panel
        yield from walk_panels(panel.get("panels", []))


def non_null_points(result):
    """A series of nothing but nulls is as empty as no series at all."""
    total = 0
    for res in result.get("results", []):
        if "error" in res:
            raise RuntimeError(res["error"])
        for series in res.get("series", []):
            for row in series.get("values", []):
                if any(v is not None for v in row[1:]):
                    total += 1
    return total


def check_dashboard(path, databases, default_db, range_):
    """`databases` maps datasource UID -> InfluxDB database, from the manifest.

    A dashboard may query more than one database - the Anker one reaches into the Pi's -
    so each target is checked against the database its own datasource points at rather
    than against a single global default.
    """
    dashboard = load_dashboard(path)
    empty, failed, ok = [], [], 0
    for panel in walk_panels(dashboard.get("panels", [])):
        ds = panel.get("datasource") or {}
        db = databases.get(ds.get("uid"), default_db)
        for target in panel.get("targets", []):
            query = target.get("query")
            if not query:
                continue
            tds = target.get("datasource") or {}
            target_db = databases.get(tds.get("uid"), db)
            label = f"{panel.get('title', '?')} / {target.get('alias') or target['refId']}"
            try:
                points = non_null_points(influx(target_db, expand(query, range_)))
            except Exception as exc:  # noqa: BLE001 - the message is the report
                failed.append((label, str(exc), query))
                continue
            if points:
                ok += 1
            else:
                empty.append((label, query))
    return ok, empty, failed


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slugs", nargs="*", help="dashboard folders to check")
    parser.add_argument("--db", default=None,
                        help="override the database; by default each datasource's "
                             "database is read from the folder's manifest.json")
    parser.add_argument("--range", dest="range_", default="24h",
                        help="window substituted for $timeFilter (default 24h)")
    args = parser.parse_args()

    folders = [DASHBOARD_DIR / s for s in args.slugs] if args.slugs else \
        sorted(p for p in DASHBOARD_DIR.iterdir() if p.is_dir())

    problems = 0
    for folder in folders:
        manifest_path = folder / "manifest.json"
        if not manifest_path.exists():
            continue
        manifest = json.loads(manifest_path.read_text())
        declared = {ds["uid"]: ds.get("database", "homeassistant")
                    for ds in manifest.get("datasources", [])}
        if args.db:
            declared = {uid: args.db for uid in declared}
        default_db = args.db or next(iter(declared.values()), "homeassistant")

        for variant in manifest.get("variants", []):
            if "file" not in variant:
                continue
            path = folder / variant["file"]
            ok, empty, failed = check_dashboard(path, declared, default_db, args.range_)
            status = "OK" if not empty and not failed else "GAPS"
            print(f"[{status}] {folder.name}/{variant['file']}: "
                  f"{ok} with data, {len(empty)} empty, {len(failed)} failed")
            for label, query in empty:
                print(f"    empty   {label}\n            {query}")
            for label, error, query in failed:
                print(f"    ERROR   {label}: {error}\n            {query}")
            problems += len(empty) + len(failed)

    if problems:
        print(f"\n{problems} query/queries returned nothing. An entity missing from the "
              f"Home Assistant InfluxDB export filter is the usual cause; a device that "
              f"has genuinely not changed state inside the window is the other.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
