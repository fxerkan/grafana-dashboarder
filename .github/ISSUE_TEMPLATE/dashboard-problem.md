---
name: Dashboard problem
about: A dashboard does not import, shows no data, or shows the wrong data
title: "[<dashboard-slug>] "
labels: bug
---

**Dashboard folder:** e.g. `dashboards/anker-solix-c300x`

**Versions:** Grafana … · InfluxDB … · platform (Raspberry Pi OS, Docker, …) …

**What happens:**

**What you expected:**

**Is the data in the database?** Paste the output — this separates "the dashboard is wrong" from
"the data is not there", and it is the first thing anyone will ask:

```
influx -database <db> -execute 'SELECT * FROM <measurement> ORDER BY time DESC LIMIT 5'
```

**Anything relevant from the Grafana panel inspector or the browser console:**
