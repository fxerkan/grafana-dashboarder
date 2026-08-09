#!/usr/bin/env python3
"""Check that every dashboard folder is consistent and importable.

Run with no arguments from anywhere in the repo:

    scripts/validate.py

Verifies, per dashboard folder:
  * manifest.json parses and has the required keys
  * every variant file listed in the manifest exists and is valid JSON
    (variants hosted in another repository are declared with `url` instead)
  * dashboard `uid` and `title` match what the manifest advertises
  * every datasource UID a dashboard references is declared in the manifest
  * alert rules reference the manifest's folderUid and a declared datasource

Exits non-zero on the first folder that fails, so it works as a CI gate.
"""

import json
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DASHBOARD_DIR = REPO_ROOT / "dashboards"
REQUIRED_MANIFEST_KEYS = ("slug", "name", "summary", "tags", "variants")

EXPRESSION_UIDS = {"__expr__", "-100", "grafana", "-- Grafana --", "-- Mixed --"}


def datasource_uids(node, found=None):
    """Every concrete datasource UID referenced anywhere in a dashboard."""
    if found is None:
        found = set()
    if isinstance(node, dict):
        ds = node.get("datasource")
        if isinstance(ds, dict) and isinstance(ds.get("uid"), str):
            uid = ds["uid"]
            if not uid.startswith("$") and uid not in EXPRESSION_UIDS:
                found.add(uid)
        if isinstance(node.get("datasourceUid"), str):
            uid = node["datasourceUid"]
            if not uid.startswith("$") and uid not in EXPRESSION_UIDS:
                found.add(uid)
        for value in node.values():
            datasource_uids(value, found)
    elif isinstance(node, list):
        for item in node:
            datasource_uids(item, found)
    return found


def check_folder(folder, errors):
    def err(msg):
        errors.append(f"{folder.name}: {msg}")

    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        err("manifest.json is missing")
        return

    try:
        manifest = json.loads(manifest_path.read_text())
    except json.JSONDecodeError as exc:
        err(f"manifest.json is not valid JSON: {exc}")
        return

    for key in REQUIRED_MANIFEST_KEYS:
        if key not in manifest:
            err(f"manifest.json is missing required key '{key}'")

    if manifest.get("slug") != folder.name:
        err(f"manifest slug '{manifest.get('slug')}' does not match folder name")

    declared = {ds["uid"] for ds in manifest.get("datasources", [])}

    for variant in manifest.get("variants", []):
        label = variant.get("id", "?")
        if "file" not in variant:
            # Variants living in another repo are referenced by URL only.
            if "url" not in variant:
                err(f"variant '{label}' has neither 'file' nor 'url'")
            continue

        path = folder / variant["file"]
        if not path.exists():
            err(f"variant '{label}' points at missing file {variant['file']}")
            continue
        try:
            dashboard = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            err(f"{variant['file']} is not valid JSON: {exc}")
            continue

        if "panels" not in dashboard:
            err(f"{variant['file']} has no 'panels' - is it a Grafana dashboard?")
        if "id" in dashboard and dashboard["id"] is not None:
            err(f"{variant['file']} still has a numeric 'id'; strip it so imports "
                "do not collide with existing dashboards")
        if variant.get("dashboardUid") and dashboard.get("uid") != variant["dashboardUid"]:
            err(f"{variant['file']} uid '{dashboard.get('uid')}' != manifest "
                f"'{variant['dashboardUid']}'")
        if variant.get("title") and dashboard.get("title") != variant["title"]:
            err(f"{variant['file']} title '{dashboard.get('title')}' != manifest "
                f"'{variant['title']}'")

        for uid in sorted(datasource_uids(dashboard) - declared):
            err(f"{variant['file']} uses datasource '{uid}' which the manifest "
                "does not declare")

    alerts = manifest.get("alerts")
    if alerts:
        path = folder / alerts["file"]
        if not path.exists():
            err(f"alerts file {alerts['file']} is missing")
            return
        try:
            rules = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            err(f"{alerts['file']} is not valid JSON: {exc}")
            return
        if not isinstance(rules, list):
            err(f"{alerts['file']} must be a JSON array of alert rules")
            return
        folder_uid = manifest.get("folderUid")
        for rule in rules:
            for key in ("uid", "title", "folderUID", "ruleGroup", "condition"):
                if key not in rule:
                    err(f"{alerts['file']}: rule {rule.get('uid', '?')} is missing '{key}'")
            if folder_uid and rule.get("folderUID") != folder_uid:
                err(f"{alerts['file']}: rule {rule.get('uid')} folderUID "
                    f"'{rule.get('folderUID')}' != manifest folderUid '{folder_uid}'")
            for uid in sorted(datasource_uids(rule) - declared):
                err(f"{alerts['file']}: rule {rule.get('uid')} uses undeclared "
                    f"datasource '{uid}'")


def main():
    folders = sorted(p for p in DASHBOARD_DIR.iterdir() if p.is_dir())
    if not folders:
        print("no dashboard folders found", file=sys.stderr)
        return 1

    errors = []
    for folder in folders:
        check_folder(folder, errors)

    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)

    if errors:
        print(f"\n{len(errors)} problem(s) in {len(folders)} dashboard folder(s)",
              file=sys.stderr)
        return 1

    print(f"OK - {len(folders)} dashboard folder(s) validated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
