# Raspberry Pi 5 Power

![Raspberry Pi 5 Power dashboard](assets/dashboard.png)

Real power consumption of a Raspberry Pi 5, measured on the board itself. The Pi 5's PMIC exposes
the current and voltage of every internal power rail through `vcgencmd pmic_read_adc`; the bundled
collector turns that into watts per rail, per component group and in total, and writes it to
InfluxDB every 10 seconds.

No smart plug, no inline USB meter, no extra hardware.

| | |
|---|---|
| **Dashboard UID** | `rpi5-power` |
| **Datasource UID** | `rpi-power-influx` (InfluxDB, InfluxQL, database `rpi_power`) |
| **Measurement** | `rpi_power`, tagged by `host` |
| **Default range** | last 6 hours, refresh 10s |
| **Alerts** | none bundled |

## Panels

| Panel | What it tells you |
|---|---|
| Current Total Power | Live board draw, as a gauge |
| Average / Peak / Minimum | Power over the selected range |
| Energy Used | Wh consumed over the selected range |
| Cost Projection | Extrapolated daily / monthly / yearly cost — **set your tariff**, see below |
| Supply Health | Undervoltage, frequency capping and throttling, now and since boot |
| Power Consumption | Total draw over time |
| Power per Rail | Watts on each individual PMIC rail |
| Power Breakdown by Component | Grouped into SoC core, memory, I/O + peripherals, WiFi/BT and HDMI |
| Temperature, Frequency and Power | The three plotted together — where thermal throttling becomes visible |
| Daily Energy Consumption | Wh per day |
| 5V Input: Voltage and Current | Input rail health; sagging voltage here means a weak supply or cable |

### What the numbers do and do not include

The PMIC measures **only the rails on the board**. Power drawn by USB devices, by an NVMe drive on
an M.2 HAT, by fans and HATs, and the losses in the 5V regulator itself are **not** in the measured
total. Real consumption at the wall is typically **1.2–1.4×** the on-board figure.

The dashboard handles this explicitly: the **Wall factor** variable (default `1.30`) produces the
"Wall consumption (est.)" series and drives the cost projection, so panels show both the *measured*
on-board power and an *estimated* wall figure side by side. Treat the on-board number as accurate
and the wall number as an estimate whose quality depends on you setting that factor sensibly for
your hardware.

## Install

### 1. InfluxDB database

```bash
influx -execute 'CREATE DATABASE rpi_power'
# optional but recommended: don't keep 10-second samples forever
influx -database rpi_power -execute \
  'CREATE RETENTION POLICY "autogen" ON "rpi_power" DURATION 90d REPLICATION 1 DEFAULT'
```

### 2. Collector on the Pi

The collector needs `vcgencmd`, so it runs **on the Raspberry Pi being measured**. Python 3.9+,
standard library only — nothing to `pip install`.

```bash
sudo mkdir -p /opt/rpi-power
sudo cp collector/rpi_power_collector.py /opt/rpi-power/
sudo chmod +x /opt/rpi-power/rpi_power_collector.py

# one-shot check before installing the service
INFLUX_URL=http://127.0.0.1:8086 python3 /opt/rpi-power/rpi_power_collector.py --once
```

That prints the per-rail breakdown and writes one point. If it works, install the service:

```bash
sudo cp collector/rpi-power-collector.service /etc/systemd/system/
sudoedit /etc/systemd/system/rpi-power-collector.service   # check User= and INFLUX_URL
sudo systemctl daemon-reload
sudo systemctl enable --now rpi-power-collector
journalctl -u rpi-power-collector -f
```

`vcgencmd` needs `/dev/vcio`, which the `video` group grants — the unit runs as an unprivileged
user with `SupplementaryGroups=video`, not as root.

| Environment variable | Default | Meaning |
|---|---|---|
| `INFLUX_URL` | `http://127.0.0.1:8086` | InfluxDB base URL |
| `INFLUX_DB` | `rpi_power` | Database name |
| `INTERVAL` | `10` | Seconds between samples |
| `HOSTNAME_TAG` | system hostname | Value of the `host` tag |
| `HTTP_PORT` | `9101` | Port of the JSON endpoint below |

### 3. Dashboard

```bash
GRAFANA_URL=http://localhost:3000 GRAFANA_AUTH='admin:your-password' \
  ../../scripts/provision.sh raspberry-pi-5-power
```

Or import `dashboard.json` through the Grafana UI and map the datasource by hand.

## Set your electricity tariff

Two textbox variables at the top of the dashboard control the cost and wall-power estimates — no
panel editing required:

| Variable | Default | Meaning |
|---|---|---|
| **Electricity tariff (TRY/kWh)** | `3.0` | Your price per kWh. Change the value for your own tariff; the label mentions TRY but the arithmetic is currency-agnostic — edit the panel unit if you want a different symbol. |
| **Wall factor (adapter + peripherals)** | `1.30` | Multiplier applied to on-board watts to estimate consumption at the wall, covering PSU losses, USB devices and NVMe. Raise it if you run a power-hungry HAT or SSD, lower it for a bare board. |

Both feed the **Cost Projection** panel and the "Wall consumption (est.)" series. Set them once and
save the dashboard to make your values the default.

## Bonus: Home Assistant sensors

The collector also serves its latest reading as JSON on port 9101, so you can pull the same numbers
into Home Assistant without touching InfluxDB:

```bash
curl http://raspberrypi.local:9101/metrics.json
```

```yaml
# configuration.yaml
sensor:
  - platform: rest
    name: RPi5 Power
    resource: http://raspberrypi.local:9101/metrics.json
    value_template: "{{ value_json.total_w | round(2) }}"
    unit_of_measurement: W
    device_class: power
    state_class: measurement
    scan_interval: 30
    json_attributes:
      - cpu_temp_c
      - cpu_freq_mhz
      - throttled_now
      - undervoltage_now
```

The endpoint returns the cached last sample plus an `age_s` field — scraping it does **not**
re-trigger `vcgencmd`, so polling it often is cheap.

## Troubleshooting

**Panels are empty.** Check the collector is writing:
`influx -database rpi_power -execute 'SELECT last(total_w) FROM rpi_power'`.

**`no PMIC data`.** `vcgencmd pmic_read_adc` returned nothing — you are either not on a Pi 5 (the
Pi 4 PMIC does not expose this) or the user lacks access to `/dev/vcio`.

**Supply Health shows undervoltage.** Genuine finding, not a dashboard bug. The Pi 5 wants a 5V/5A
USB-C supply; most "fast chargers" negotiate 3A and brown out under load.

**Numbers look low.** Expected — see [what the numbers include](#what-the-numbers-do-and-do-not-include).
