#!/usr/bin/env bash
# Provision dashboards from this repo into a running Grafana (idempotent).
#
# Usage:
#   scripts/provision.sh                       # every dashboard that has a manifest
#   scripts/provision.sh raspberry-pi-5-power  # only the given slugs
#
# Configuration (environment variables):
#   GRAFANA_URL    Grafana base URL              (default http://localhost:3000)
#   GRAFANA_AUTH   basic auth "user:password"    (default admin:admin)
#   GRAFANA_TOKEN  service account token; takes precedence over GRAFANA_AUTH
#   INFLUX_URL     InfluxDB base URL used for created datasources
#                                                (default http://localhost:8086)
#   INFLUX_USER    InfluxDB username, optional
#   INFLUX_PASS    InfluxDB password, optional
#   SKIP_DATASOURCES=1   do not create/update datasources
#   SKIP_ALERTS=1        do not create/update alert rules
#   GRAFANA_ALERT_RECEIVER  pin alert rules to this contact point; by default they
#                           follow the default notification policy
#
# Never hardcode credentials in this file - pass them in the environment:
#   GRAFANA_URL=http://pi:3000 GRAFANA_AUTH=admin:'s3cr3t' scripts/provision.sh
#
# Or keep them in the gitignored _credentials/grafana.env, which this script
# reads on startup - run scripts/grafana-token.sh once to create it.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Local credential store, if the operator made one. It is gitignored - see
# _credentials/README.md. Values already exported win over the file, so a
# one-off GRAFANA_URL=... prefix still overrides it.
CRED_FILE="${GRAFANA_ENV_FILE:-$REPO_ROOT/_credentials/grafana.env}"
if [ -f "$CRED_FILE" ]; then
  while IFS='=' read -r key value; do
    case "$key" in ''|\#*) continue ;; esac
    [ -z "${!key:-}" ] && export "$key=$value"
  done <"$CRED_FILE"
fi

GRAFANA_URL="${GRAFANA_URL:-http://localhost:3000}"
GRAFANA_AUTH="${GRAFANA_AUTH:-admin:admin}"
INFLUX_URL="${INFLUX_URL:-http://localhost:8086}"
INFLUX_USER="${INFLUX_USER:-}"
INFLUX_PASS="${INFLUX_PASS:-}"

DASHBOARD_DIR="$REPO_ROOT/dashboards"

# curl with whichever auth mechanism is configured
api() {
  if [ -n "${GRAFANA_TOKEN:-}" ]; then
    curl -sS -H "Authorization: Bearer $GRAFANA_TOKEN" "$@"
  else
    curl -sS -u "$GRAFANA_AUTH" "$@"
  fi
}

api_code() { api -o /dev/null -w '%{http_code}' "$@"; }

wait_for_grafana() {
  local code=""
  for i in $(seq 1 30); do
    code=$(api_code "$GRAFANA_URL/api/org" || true)
    [ "$code" = "200" ] && { echo "Grafana is reachable at $GRAFANA_URL"; return 0; }
    echo "  Grafana not ready yet (HTTP $code), retrying in 10s... ($i/30)"
    sleep 10
  done
  echo "Could not authenticate against Grafana (HTTP $code)" >&2
  return 1
}

# create_datasource <uid> <name> <influx_db>
create_datasource() {
  local uid="$1" name="$2" db="$3" body
  body=$(python3 - "$uid" "$name" "$db" "$INFLUX_URL" "$INFLUX_USER" "$INFLUX_PASS" <<'PY'
import json, sys
uid, name, db, url, user, password = sys.argv[1:7]
ds = {
    "name": name, "type": "influxdb", "uid": uid, "access": "proxy",
    "url": url, "database": db, "isDefault": False,
    "jsonData": {"version": "InfluxQL", "dbName": db,
                 "httpMode": "GET", "timeInterval": "10s"},
}
if user:
    ds["user"] = user
if password:
    ds["secureJsonData"] = {"password": password}
json.dump(ds, sys.stdout)
PY
)
  # Create first; if it already exists, update it.
  api -o /dev/null -X POST "$GRAFANA_URL/api/datasources" \
    -H 'Content-Type: application/json' -d "$body" || true
  echo "  datasource $name ($uid) -> $(api_code -X PUT \
    "$GRAFANA_URL/api/datasources/uid/$uid" \
    -H 'Content-Type: application/json' -d "$body")"
}

# import_dashboard <dashboard.json> <folder-uid|"">
# Dashboards are committed with placeholder device identifiers, because this repo is
# public and a MAC address or a room name is not ours to publish. substitutions.env maps
# them to whatever yours are, and is applied on the way to Grafana so the committed JSON
# never has to be edited. See _credentials/README.md.
SUBST_FILE="${SUBSTITUTIONS_FILE:-$REPO_ROOT/_credentials/substitutions.env}"

# subst <file> - print the file with every substitution applied
subst() {
  if [ ! -f "$SUBST_FILE" ]; then
    cat "$1"
    return
  fi
  python3 - "$1" "$SUBST_FILE" <<'PY'
import sys
text = open(sys.argv[1], encoding="utf-8").read()
for line in open(sys.argv[2], encoding="utf-8"):
    line = line.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    placeholder, value = line.split("=", 1)
    text = text.replace(placeholder.strip(), value.strip())
sys.stdout.write(text)
PY
}

import_dashboard() {
  local file="$1" folder_uid="${2:-}" payload src
  # `python3 -` takes its program on stdin, so the substituted JSON goes via a file
  # rather than a pipe.
  src=$(mktemp /tmp/gd-dashboard-XXXXXX.json)
  subst "$file" > "$src"
  payload=$(python3 - "$src" "$folder_uid" <<'PY'
import json, sys
path, folder_uid = sys.argv[1], sys.argv[2]
dash = json.load(open(path, encoding="utf-8"))
dash.pop("id", None)          # let Grafana assign the numeric id
body = {"dashboard": dash, "overwrite": True,
        "message": "grafana-dashboarder provision.sh"}
if folder_uid:
    body["folderUid"] = folder_uid
json.dump(body, sys.stdout)
PY
)
  rm -f "$src"
  echo "  dashboard $(basename "$file") -> $(printf '%s' "$payload" | api \
    -o /dev/null -w '%{http_code}' -X POST "$GRAFANA_URL/api/dashboards/db" \
    -H 'Content-Type: application/json' --data-binary @-)"
}

# ensure_folder <uid> <title>
ensure_folder() {
  local uid="$1" title="$2"
  if [ "$(api_code "$GRAFANA_URL/api/folders/$uid")" = "200" ]; then
    return 0
  fi
  api -o /dev/null -X POST "$GRAFANA_URL/api/folders" \
    -H 'Content-Type: application/json' \
    -d "$(python3 -c 'import json,sys;json.dump({"uid":sys.argv[1],"title":sys.argv[2]},sys.stdout)' "$uid" "$title")"
  echo "  folder '$title' ($uid) created"
}

# import_alerts <alerts.json> <group-interval-seconds>
import_alerts() {
  local file="$1" interval="${2:-60}" uid
  # Alert rules carry the same placeholders as the dashboards, so they go through the
  # same substitution before anything reads them.
  subst "$file" > /tmp/gd-alerts-src.json
  file=/tmp/gd-alerts-src.json
  for uid in $(python3 -c 'import json,sys;print("\n".join(r["uid"] for r in json.load(open(sys.argv[1]))))' "$file"); do
    python3 -c 'import json,sys
rules = json.load(open(sys.argv[1]))
rule = next(r for r in rules if r["uid"] == sys.argv[2])
# Rules ship without a receiver so they follow the default notification policy;
# GRAFANA_ALERT_RECEIVER pins them to one contact point instead.
if sys.argv[3]:
    rule["notification_settings"] = {"receiver": sys.argv[3]}
json.dump(rule, sys.stdout)' "$file" "$uid" "${GRAFANA_ALERT_RECEIVER:-}" > /tmp/gd-alert.json

    # X-Disable-Provenance keeps the rules editable in the Grafana UI afterwards.
    if [ "$(api_code "$GRAFANA_URL/api/v1/provisioning/alert-rules/$uid")" = "200" ]; then
      echo "  alert $uid (updated) -> $(api -o /dev/null -w '%{http_code}' \
        -X PUT "$GRAFANA_URL/api/v1/provisioning/alert-rules/$uid" \
        -H 'Content-Type: application/json' -H 'X-Disable-Provenance: true' \
        --data-binary @/tmp/gd-alert.json)"
    else
      echo "  alert $uid (created) -> $(api -o /dev/null -w '%{http_code}' \
        -X POST "$GRAFANA_URL/api/v1/provisioning/alert-rules" \
        -H 'Content-Type: application/json' -H 'X-Disable-Provenance: true' \
        --data-binary @/tmp/gd-alert.json)"
    fi
  done
  rm -f /tmp/gd-alert.json

  # Evaluation interval of each rule group referenced by the file
  python3 -c 'import json,sys
rules = json.load(open(sys.argv[1]))
seen = {(r["folderUID"], r["ruleGroup"]) for r in rules}
print("\n".join(f"{f}\t{g}" for f, g in sorted(seen)))' "$file" |
  while IFS=$'\t' read -r folder group; do
    echo "  rule group '$group' (${interval}s) -> $(api -o /dev/null -w '%{http_code}' \
      -X PUT "$GRAFANA_URL/api/v1/provisioning/folder/$folder/rule-groups/$group" \
      -H 'Content-Type: application/json' -H 'X-Disable-Provenance: true' \
      -d "$(python3 -c 'import json,sys;json.dump({"title":sys.argv[1],"folderUid":sys.argv[2],"interval":int(sys.argv[3])},sys.stdout)' "$group" "$folder" "$interval")")"
  done
  rm -f /tmp/gd-alerts-src.json
}

provision_one() {
  local dir="$1" manifest="$1/manifest.json"
  [ -f "$manifest" ] || { echo "== $(basename "$dir"): no manifest.json, skipped"; return 0; }

  local name; name=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["name"])' "$manifest")
  echo "== $name"

  if [ -z "${SKIP_DATASOURCES:-}" ]; then
    python3 -c 'import json,sys
m = json.load(open(sys.argv[1]))
for ds in m.get("datasources", []):
    print("\t".join([ds["uid"], ds["name"], ds["database"]]))' "$manifest" |
    while IFS=$'\t' read -r uid ds_name db; do
      create_datasource "$uid" "$ds_name" "$db"
    done
  fi

  local folder_uid folder_title
  folder_uid=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("folderUid",""))' "$manifest")
  folder_title=$(python3 -c 'import json,sys;m=json.load(open(sys.argv[1]));print(m.get("folderTitle") or m["name"])' "$manifest")
  [ -n "$folder_uid" ] && ensure_folder "$folder_uid" "$folder_title"

  # Variants maintained in another repository have a 'url' and no local 'file'.
  local local_variants
  local_variants=$(python3 -c 'import json,sys
m = json.load(open(sys.argv[1]))
print("\n".join(v["file"] for v in m.get("variants", []) if "file" in v))' "$manifest")

  if [ -z "$local_variants" ]; then
    local repo
    repo=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("external",{}).get("repository",""))' "$manifest")
    if [ -n "$repo" ]; then
      echo "  no local dashboard files - maintained at $repo"
    else
      echo "  no local dashboard files to import"
    fi
  else
    while read -r rel; do
      [ -n "$rel" ] && import_dashboard "$dir/$rel" "$folder_uid"
    done <<< "$local_variants"
  fi

  local alerts interval
  alerts=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("alerts",{}).get("file",""))' "$manifest")
  interval=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("alerts",{}).get("intervalSeconds",60))' "$manifest")
  if [ -n "$alerts" ] && [ -z "${SKIP_ALERTS:-}" ]; then
    import_alerts "$dir/$alerts" "$interval"
  fi
}

command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 1; }
command -v curl >/dev/null || { echo "curl is required" >&2; exit 1; }

wait_for_grafana

if [ "$#" -gt 0 ]; then
  for slug in "$@"; do
    [ -d "$DASHBOARD_DIR/$slug" ] || { echo "unknown dashboard: $slug" >&2; exit 1; }
    provision_one "$DASHBOARD_DIR/$slug"
  done
else
  for dir in "$DASHBOARD_DIR"/*/; do
    provision_one "${dir%/}"
  done
fi

echo "Done."
