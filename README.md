<p align="center">
  <img src="custom_components/svenska_kraftsystemet/brand/icon@2x.png" width="200" alt="Svenska kraftsystemet logo">
</p>

# Svenska kraftsystemet – Home Assistant

An unofficial Home Assistant integration for Swedish electricity generation, consumption, international physical flows, **Nordic grid frequency**, and **individual Swedish nuclear-reactor capacity and outage information**.

Data is provided by the **ENTSO-E Transparency Platform**, optional **Fingrid Open Data**, and **Nord Pool Urgent Market Messages (UMM)**.

**Stable release: v0.1.15** (to be published after final checks). See [releases](https://github.com/JojjeHA/svenska-kraftsystemet/releases).

> **Disclaimer:** Independent community project, not affiliated with or endorsed by Svenska kraftnät, Nord Pool, Fingrid, ENTSO-E, Vattenfall, OKG, or Home Assistant. Published data can be delayed, revised, incomplete or missing. Do not use it for safety-critical or operational decisions.

## Features

- Reported generation by production type from ENTSO-E in SE1–SE4; calculated nuclear/hydro/wind/other totals and shares
- National and bidding-zone electricity consumption; international physical imports, exports and net flows
- ENTSO-E collection every **15 minutes**, with selective retries, completeness checks and a bounded in-memory fallback
- **Optional** Nordic grid frequency from Fingrid dataset 177: an independent 60-second polling cycle with a separate Fingrid API key
- **Nord Pool UMM nuclear monitoring (no additional API key):** the six operating Swedish reactor units — Forsmark 1–3, Ringhals 3–4 and Oskarshamn 3
- **31 nuclear sensors:** five per reactor (installed MW, available MW, unavailable MW, availability %, outage status) plus installed-capacity total for Sweden
- Installed nuclear capacity uses published reference values until a validated UMM report supplies an updated capacity. Reported capacities can be persisted between restarts
- UMM information such as event period, planned/unplanned classification, reason, remarks, publication time, message revision and link to the original report
- Separate Nord Pool 30-minute coordinator to avoid interrupting ENTSO-E or Fingrid polling
- Optional dashboard examples, including frequency gauge and a compact blue nuclear availability card

**Important:** Nord Pool's *available capacity* is **not actual measured generation**. No UMM message does **not** mean 100% availability. Missing availability values are intentionally unknown, and the nuclear capacity total does not imply all six units are producing.

## Install with HACS

1. Add `https://github.com/JojjeHA/svenska-kraftsystemet` as a custom **Integration** repository in HACS.
2. Install **Svenska kraftsystemet**, restart Home Assistant, and add the integration under **Settings → Devices & services**.
3. Enter your **ENTSO-E Transparency Platform API token**.
4. Optionally use **Configure** to enter a **Fingrid Open Data API key** for Nordic frequency.
5. Nord Pool UMM data and nuclear sensors are enabled automatically; no Nord Pool key or custom helpers are needed.

Requires **Home Assistant 2026.11.0 or newer**, internet access and an ENTSO-E API token. See [installation](docs/installation.md) for details, including upgrades and entity IDs.

## Documentation

- [Installation, credentials and configuration](docs/installation.md)
- [Sensors and calculations](docs/sensors.md)
- [Nord Pool nuclear monitoring: data, limitations and entities](docs/nuclear.md)
- [Nuclear dashboard example (complete drop-in YAML)](docs/nuclear-dashboard.md)
- [Other dashboard examples and Nordic frequency gauge](docs/dashboard.md)
- [Data reliability, freshness and limitations](docs/data-and-limitations.md)
- [Changelog](docs/changelog.md)

## Support

[Issues and feature requests](https://github.com/JojjeHA/svenska-kraftsystemet/issues). Share Home Assistant version, integration version and relevant logs, but **never post API tokens**.

Sources: [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/), [Fingrid Open Data](https://data.fingrid.fi/), [Nord Pool UMM](https://umm.nordpoolgroup.com/). Licensed under [MIT](LICENSE).
