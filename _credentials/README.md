# Local credential store

Everything in this directory except this README and `*.example` is **gitignored**. Real secrets
stay on your machine; nothing here reaches the public repository.

Two files live here:

| File | Holds |
|---|---|
| `grafana.env` | how to reach Grafana, and the token to do it with |
| `substitutions.env` | your device identifiers, mapped onto the placeholders the dashboards ship with |

## Setup

```bash
scripts/grafana-token.sh
```

It prompts for the Grafana admin password (never echoed, never written to disk), creates a service
account called `dashboarder-provisioner` with the Admin role, mints a token for it, and writes
`_credentials/grafana.env` with mode 600.

To do it by hand instead:

```bash
cp _credentials/grafana.env.example _credentials/grafana.env
chmod 600 _credentials/grafana.env
$EDITOR _credentials/grafana.env
```

## Use

`scripts/provision.sh` sources `_credentials/grafana.env` on startup if it exists, so no
environment prefix is needed:

```bash
scripts/provision.sh anker-solix-c300x
```

Anything already set in your environment wins over the file, so a one-off target still works:

```bash
GRAFANA_URL=http://other-host:3000 scripts/provision.sh anker-solix-c300x
```

## Device identifiers

Not a secret, but the same problem in a different shape. This repository is public, so dashboards
that query a specific device — the Fujitsu Airstage, whose entities are named after its MAC address
— ship with a **placeholder** rather than one household's real identifier. Out of the box those
panels query a device that does not exist.

```bash
cp _credentials/substitutions.env.example _credentials/substitutions.env
chmod 600 _credentials/substitutions.env
$EDITOR _credentials/substitutions.env
```

`provision.sh` rewrites the JSON in flight on the way to Grafana, and `check-queries.py` applies
the same map, so the committed dashboards stay untouched, `git status` stays clean and a `git pull`
never clobbers your names. Set `SUBSTITUTIONS_FILE` to point elsewhere, or delete the file to
provision the placeholders verbatim.

The same mechanism handles room names, which are the more common case: a purifier you called
`Kitchen` produces `sensor.kitchen_pm2_5`, and every measurement in these dashboards is an entity
ID. The example file lists the ones each dashboard uses.

## Rules

- Never move a value out of this directory into a tracked file. `scripts/validate.py` does not
  check for secrets — the `.gitignore` entry is the only thing standing between a token and a
  public commit, so do not weaken it.
- Revoke a leaked token in Grafana under **Administration → Service accounts →
  dashboarder-provisioner → Tokens**. Deleting the line from `grafana.env` does not revoke it.
- Rotate by deleting the token in that screen and re-running `scripts/grafana-token.sh`.
