#!/usr/bin/env python3
"""Point a dashboard at datasources you already have.

Every dashboard in this repo refers to its datasources by UID (for example
`rpi-power-influx`). If your Grafana already has an InfluxDB datasource under a
different UID, rewrite the dashboard instead of creating a duplicate datasource.

    # what does this dashboard expect?
    scripts/retarget-datasource.py dashboards/raspberry-pi-5-power/dashboard.json --list

    # rewrite one UID, in place
    scripts/retarget-datasource.py dashboards/raspberry-pi-5-power/dashboard.json \
        --map rpi-power-influx=P1234567890ABCDEF --in-place

    # or write the result somewhere else
    scripts/retarget-datasource.py dashboards/anker-solix-c300x/dashboard.json \
        --map ha-influx=my-influx -o /tmp/anker.json
"""

import argparse
import json
import sys

# Grafana's built-in pseudo-datasources: never real UIDs, never worth retargeting.
BUILTIN_UIDS = {"__expr__", "-100", "grafana", "-- Grafana --", "-- Mixed --",
                "-- Dashboard --"}


def walk(node, fn):
    """Apply fn to every dict in the tree, depth first."""
    if isinstance(node, dict):
        fn(node)
        for value in node.values():
            walk(value, fn)
    elif isinstance(node, list):
        for item in node:
            walk(item, fn)


def datasource_uids(dashboard):
    """UIDs referenced by panels/targets/annotations/templating, in stable order."""
    found = []

    def visit(node):
        ds = node.get("datasource")
        if isinstance(ds, dict) and isinstance(ds.get("uid"), str):
            uid = ds["uid"]
            # ${DS_*} and $datasource are template variables, not real UIDs
            if not uid.startswith("$") and uid not in BUILTIN_UIDS and uid not in found:
                found.append(uid)

    walk(dashboard, visit)
    return found


def retarget(dashboard, mapping):
    count = 0

    def visit(node):
        nonlocal count
        ds = node.get("datasource")
        if isinstance(ds, dict) and ds.get("uid") in mapping:
            ds["uid"] = mapping[ds["uid"]]
            count += 1

    walk(dashboard, visit)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dashboard", help="path to a dashboard JSON file")
    parser.add_argument("--list", action="store_true",
                        help="print the datasource UIDs the dashboard references and exit")
    parser.add_argument("--map", action="append", default=[], metavar="OLD=NEW",
                        help="rewrite datasource UID OLD to NEW (repeatable)")
    parser.add_argument("-o", "--output", help="write to this file (default: stdout)")
    parser.add_argument("--in-place", action="store_true",
                        help="overwrite the input file")
    args = parser.parse_args()

    with open(args.dashboard) as fh:
        dashboard = json.load(fh)

    if args.list or not args.map:
        for uid in datasource_uids(dashboard):
            print(uid)
        if not args.map:
            return 0

    mapping = {}
    for pair in args.map:
        if "=" not in pair:
            parser.error(f"--map expects OLD=NEW, got {pair!r}")
        old, new = pair.split("=", 1)
        mapping[old] = new

    unknown = set(mapping) - set(datasource_uids(dashboard))
    if unknown:
        print(f"warning: not referenced by this dashboard: {', '.join(sorted(unknown))}",
              file=sys.stderr)

    count = retarget(dashboard, mapping)
    text = json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n"

    if args.in_place:
        with open(args.dashboard, "w") as fh:
            fh.write(text)
        print(f"rewrote {count} datasource reference(s) in {args.dashboard}",
              file=sys.stderr)
    elif args.output:
        with open(args.output, "w") as fh:
            fh.write(text)
        print(f"rewrote {count} datasource reference(s) -> {args.output}",
              file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
