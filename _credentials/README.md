# Local credential store

Everything in this directory except this README and `*.example` is **gitignored**. Real secrets
stay on your machine; nothing here reaches the public repository.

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

## Rules

- Never move a value out of this directory into a tracked file. `scripts/validate.py` does not
  check for secrets — the `.gitignore` entry is the only thing standing between a token and a
  public commit, so do not weaken it.
- Revoke a leaked token in Grafana under **Administration → Service accounts →
  dashboarder-provisioner → Tokens**. Deleting the line from `grafana.env` does not revoke it.
- Rotate by deleting the token in that screen and re-running `scripts/grafana-token.sh`.
