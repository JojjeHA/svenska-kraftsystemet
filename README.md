<p align="center">
  <img src="custom_components/svenska_kraftsystemet/brand/icon@2x.png" width="200" alt="Svenska kraftsystemet logo">
</p>

# Svenska kraftsystemet – Home Assistant

An unofficial Home Assistant integration for Swedish electricity generation, consumption, international physical flows, **Nordic grid frequency**, and **Swedish nuclear-reactor generation, capacity and outage information**.

Data sources are **ENTSO-E Transparency Platform**, optional **Fingrid Open Data**, **Nord Pool Urgent Market Messages (UMM)**, and public nuclear-production readings published by **Vattenfall** and **OKG**.

**Latest stable release: [v0.1.16](https://github.com/JojjeHA/svenska-kraftsystemet/releases/tag/v0.1.16).**

> **Disclaimer:** Independent community project, not affiliated with or endorsed by Svenska kraftnät, Nord Pool, Fingrid, ENTSO-E, Vattenfall, OKG, or Home Assistant. Published data can be delayed, revised, incomplete or missing. Do not use it for safety-critical or operational decisions.

## Features

- Reported generation by production type from ENTSO-E in SE1–SE4; calculated nuclear/hydro/wind/other totals and shares
- National and bidding-zone electricity consumption; international physical imports, exports and net flows
- ENTSO-E collection every **15 minutes**, with selective retries, completeness checks and a bounded in-memory fallback
- **Optional** Nordic grid frequency from Fingrid dataset 177: independent 60-second polling, using a separate Fingrid API key
- **Nord Pool UMM nuclear monitoring (no additional API key):** Forsmark 1–3, Ringhals 3–4 and Oskarshamn 3
- **31 nuclear UMM sensors:** five per reactor (installed MW, available MW, unavailable MW, availability %, outage status), plus total installed capacity
- UMM information such as event period, planned/unplanned classification, reason, remarks, publication time, message revision and link
- **New in v0.1.16: 10 measured-generation sensors** — six individual reactors and four totals (Forsmark, Ringhals, Oskarshamn and Sweden)
- Measured reactor output from **Vattenfall** (Forsmark and Ringhals) and **OKG** (Oskarshamn), polled separately every **5 minutes** with measurement timestamps and source information
- Stale readings rejected; incomplete totals are unavailable. An actual reading of **0 MW is preserved as zero**
- Separate coordinators mean a plant-source failure does not prevent ENTSO-E, Fingrid or UMM data collection
- Optional dashboard examples, including frequency gauge and a compact blue nuclear card featuring actual measured output and UMM status

**Important:** *Measured production* is **not** the same as Nord Pool *available capacity* or *installed capacity*. A missing UMM does not establish 100% availability. A reactor can produce 0 MW even while the available capacity is unknown.

## Install with HACS

1. Add `https://github.com/JojjeHA/svenska-kraftsystemet` as a custom **Integration** repository in HACS.
2. Install **Svenska kraftsystemet**, restart Home Assistant, and add the integration under **Settings → Devices & services**.
3. Enter an **ENTSO-E Transparency Platform API token**.
4. Optionally use **Configure** to enter a **Fingrid Open Data API key**.
5. The Nord Pool UMM and measured nuclear-generation sensors are included automatically; neither source needs an additional key.

Requires **Home Assistant 2026.11.0 or newer**, internet access and an ENTSO-E API token. For upgrades and entity IDs, see [installation](docs/installation.md).

## Documentation

- [Installation, credentials and upgrades](docs/installation.md)
- [Sensors and calculations](docs/sensors.md)
- [Measured reactor generation: sources, attributes and limitations](docs/reactor-generation.md)
- [Nord Pool nuclear monitoring: capacity, outages and entities](docs/nuclear.md)
- [Nuclear dashboard – actual production and UMM information (complete YAML)](docs/nuclear-dashboard.md)
- [Other dashboard examples and Nordic frequency gauge](docs/dashboard.md)
- [Data reliability, freshness and limitations](docs/data-and-limitations.md)
- [Changelog](docs/changelog.md)

## Support

[Issues and feature requests](https://github.com/JojjeHA/svenska-kraftsystemet/issues). Share Home Assistant version, integration version and relevant logs, but **never post API tokens or cookies**.

Sources: [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/), [Fingrid Open Data](https://data.fingrid.fi/), [Nord Pool UMM](https://umm.nordpoolgroup.com/), [Vattenfall](https://karnkraft.vattenfall.se/) and [OKG](https://okg.se/). Licensed under [MIT](LICENSE).
