#!/usr/bin/env bash
# Mint a Grafana service account token and store it in _credentials/grafana.env.
#
# Usage:
#   scripts/grafana-token.sh                       # prompts for URL and admin password
#   GRAFANA_URL=http://pi:3003 scripts/grafana-token.sh
#
# The admin password is read from the terminal, used for the two API calls that
# create the service account and its token, and then discarded. It is never
# written to disk, never passed on a command line where `ps` could see it, and
# never placed in the environment of a child process.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CRED_DIR="$REPO_ROOT/_credentials"
ENV_FILE="$CRED_DIR/grafana.env"
SA_NAME="${SA_NAME:-dashboarder-provisioner}"
TOKEN_NAME="${TOKEN_NAME:-provisioning}"

GRAFANA_URL="${GRAFANA_URL:-}"
if [ -z "$GRAFANA_URL" ]; then
  read -rp "Grafana URL [http://localhost:3000]: " GRAFANA_URL
  GRAFANA_URL="${GRAFANA_URL:-http://localhost:3000}"
fi
GRAFANA_URL="${GRAFANA_URL%/}"

ADMIN_USER="${ADMIN_USER:-admin}"
read -rsp "Grafana password for '$ADMIN_USER': " ADMIN_PASS
echo

# curl reads the credentials from stdin so they never appear in the process list
api() {
  local method="$1" path="$2" body="${3:-}"
  if [ -n "$body" ]; then
    curl -sS -K- -X "$method" -H 'Content-Type: application/json' \
      -d "$body" "$GRAFANA_URL$path" <<<"user = \"$ADMIN_USER:$ADMIN_PASS\""
  else
    curl -sS -K- -X "$method" "$GRAFANA_URL$path" <<<"user = \"$ADMIN_USER:$ADMIN_PASS\""
  fi
}

echo "Checking credentials against $GRAFANA_URL ..."
if ! api GET /api/org | grep -q '"id"'; then
  echo "error: could not authenticate as '$ADMIN_USER'." >&2
  exit 1
fi

# Reuse the service account if a previous run already made it
sa_id="$(api GET "/api/serviceaccounts/search?query=$SA_NAME" |
  python3 -c 'import sys,json;d=json.load(sys.stdin).get("serviceAccounts") or [];print(d[0]["id"] if d else "")')"

if [ -z "$sa_id" ]; then
  echo "Creating service account '$SA_NAME' ..."
  sa_id="$(api POST /api/serviceaccounts \
    "{\"name\":\"$SA_NAME\",\"role\":\"Admin\",\"isDisabled\":false}" |
    python3 -c 'import sys,json;print(json.load(sys.stdin).get("id",""))')"
  [ -n "$sa_id" ] || { echo "error: service account was not created." >&2; exit 1; }
else
  echo "Reusing existing service account '$SA_NAME' (id $sa_id)."
fi

# Token names must be unique per service account; suffix until one is free
suffix=""; n=1
while api GET "/api/serviceaccounts/$sa_id/tokens" |
      grep -q "\"name\":\"$TOKEN_NAME$suffix\""; do
  n=$((n + 1)); suffix="-$n"
done

echo "Creating token '$TOKEN_NAME$suffix' ..."
token="$(api POST "/api/serviceaccounts/$sa_id/tokens" \
  "{\"name\":\"$TOKEN_NAME$suffix\"}" |
  python3 -c 'import sys,json;print(json.load(sys.stdin).get("key",""))')"
[ -n "$token" ] || { echo "error: token was not returned." >&2; exit 1; }

unset ADMIN_PASS

mkdir -p "$CRED_DIR"
umask 077
influx_url="${INFLUX_URL:-http://localhost:8086}"
if [ -f "$ENV_FILE" ]; then
  # keep whatever InfluxDB settings are already configured
  influx_url="$(sed -n 's/^INFLUX_URL=//p' "$ENV_FILE" | tail -1)"
  influx_url="${influx_url:-${INFLUX_URL:-http://localhost:8086}}"
  cp "$ENV_FILE" "$ENV_FILE.bak"
  chmod 600 "$ENV_FILE.bak"
  echo "Previous file kept as $ENV_FILE.bak"
fi

cat >"$ENV_FILE" <<EOF
# Written by scripts/grafana-token.sh - gitignored, do not commit.
# Revoke this token in Grafana under Administration -> Service accounts -> $SA_NAME.
GRAFANA_URL=$GRAFANA_URL
GRAFANA_TOKEN=$token
INFLUX_URL=$influx_url
EOF
chmod 600 "$ENV_FILE"

echo
echo "Wrote $ENV_FILE (mode 600)."
echo "Verifying the token ..."
code="$(curl -sS -o /dev/null -w '%{http_code}' \
  -H "Authorization: Bearer $token" "$GRAFANA_URL/api/org")"
if [ "$code" = "200" ]; then
  echo "Token works. Now run:  scripts/provision.sh <slug>"
else
  echo "warning: token check returned HTTP $code." >&2
  exit 1
fi
