<p align="center">
  <img src="custom_components/svenska_kraftsystemet/brand/icon@2x.png" width="200" alt="Svenska kraftsystemet logo">
</p>

# Svenska kraftsystemet – Home Assistant

[![Automated tests](https://github.com/JojjeHA/svenska-kraftsystemet/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/JojjeHA/svenska-kraftsystemet/actions/workflows/tests.yml)

An unofficial Home Assistant integration for Swedish electricity generation, consumption, international physical flows, **Nordic grid frequency**, **Swedish nuclear-reactor generation, capacity and outage information**, and experimental **strategic-reserve monitoring for Karlshamn G2**.

Data sources are **ENTSO-E Transparency Platform**, **Statnett**, **Nord Pool Urgent Market Messages (UMM)**, and public nuclear-production readings published by **Vattenfall** and **OKG**.

**Latest stable release: [v0.1.20](https://github.com/JojjeHA/svenska-kraftsystemet/releases/tag/v0.1.20).**

**New in v0.1.20:** Nordic grid frequency from Statnett, automatic configuration migration, 30-second polling, two-decimal suggested display precision and no separate frequency API key.

> **Disclaimer:** Independent community project, not affiliated with or endorsed by Svenska kraftnät, Statnett, Nord Pool, ENTSO-E, Vattenfall, OKG, or Home Assistant. Published data can be delayed, revised, incomplete or missing. Do not use it for safety-critical or operational decisions.

## Features

- Reported generation by production type from ENTSO-E in SE1–SE4; calculated nuclear/hydro/wind/other totals and shares
- National and bidding-zone electricity consumption; international physical imports, exports and net flows
- ENTSO-E collection every **15 minutes**, with selective retries, completeness checks, independent reporting timestamps and bounded group caches
- **Since v0.1.19:** Independently synchronized national import, export and net-flow snapshots, without additional ENTSO-E API requests
- **New in v0.1.20:** Automatic Nordic grid frequency from Statnett, independently polled every **30 seconds**, without a separate API key
- Latest published frequency measurement with two-decimal suggested display precision, original measurement timestamp and data-age diagnostics in seconds
- Bounded frequency cache fallback during temporary API interruptions, with a maximum measurement age of five minutes
- Automatic migration from Fingrid to Statnett, preserving existing frequency sensor and device identifiers
- **Nord Pool UMM nuclear monitoring (no additional API key):** Forsmark 1–3, Ringhals 3–4 and Oskarshamn 3
- **31 nuclear UMM sensors:** five per reactor (installed MW, available MW, unavailable MW, availability %, outage status), plus total installed capacity
- UMM information such as event period, planned/unplanned classification, reason, remarks, publication time, message revision and link
- **Since v0.1.16: 10 measured-generation sensors** — six individual reactors and four totals (Forsmark, Ringhals, Oskarshamn and Sweden)
- Measured reactor output from **Vattenfall** (Forsmark and Ringhals) and **OKG** (Oskarshamn), polled separately every **5 minutes** with measurement timestamps and source information
- Stale readings rejected; incomplete totals are unavailable. An actual reading of **0 MW is preserved as zero**
- Separate coordinators mean a plant-source failure does not prevent ENTSO-E, Statnett or UMM data collection
- **Included since stable v0.1.17 (experimental diagnostics):** Karlshamn G2 strategic-reserve diagnostics via independent Nord Pool UMM requests (SE4), with contract status, contracted MW and latest matching UMM. Its status remains deliberately **unknown** during the contract period until actual activation messages can be verified; neither UMM presence nor a production start proves reserve activation
- **Since v0.1.18:** Five ENTSO-E 14.1.B sensors for reported installed capacity (four production groups and national total), and four indicative utilization percentage sensors. Reported units are not necessarily the complete national installed capacity; smaller units can be absent. Annual capacity data is independently collected, normally weekly, and cached across restarts for the same reporting year.
- Optional coordinated, frosted-blue, clickable `custom:button-card` dashboards for [Sweden's electricity system](docs/grid-dashboard.md), [nuclear generation](docs/nuclear-dashboard.md), [the strategic reserve](docs/strategic-reserve-dashboard.md) and [installed-capacity utilization](docs/installed-capacity-dashboard.md)

**Important:** *Measured production* is **not** the same as Nord Pool *available capacity* or *installed capacity*. The ENTSO-E 14.1.B installed-capacity dataset is a separate, potentially incomplete published unit inventory, distinct from the six-reactor UMM/reference capacities. A missing UMM does not establish 100% availability. A reactor can produce 0 MW even while the available capacity is unknown.

## Data availability and reliability

Version v0.1.19 introduced improved sensor availability during temporary API interruptions and asynchronous reporting, while preserving existing data-integrity safeguards. Version v0.1.20 retains these safeguards and introduces Statnett as the Nordic grid-frequency source.

### ENTSO-E

- Independent caches for production, consumption, individual border pairs and synchronized national flows.
- Temporary cache fallback for less than 60 minutes after the last successful verification.
- Absolute measurement age limited to six hours.
- Repeated valid measurements can renew verification time without changing the original reporting timestamp.
- National import, export and net flows use the latest complete common reporting interval across all international border pairs.
- Individual border sensors can retain their own newer reporting timestamps.
- Production-minus-consumption calculations continue to require matching reporting timestamps.

### Statnett

- Independent polling every 30 seconds.
- Uses the public `Frequency/BySecond` endpoint with a three-minute lookback.
- Selects the latest published measurement, not an average of the returned time series.
- Validates measurement timestamps, time-series interval, sample count and the latest frequency value.
- Temporary API interruptions may retain the last valid measurement.
- Maximum measurement age of five minutes, evaluated during updates and sensor availability checks.
- Permanent API failures are not hidden by cached readings.
- Original measurement timestamps are preserved.
- No separate API key is required.
- The published time series may contain repeated values. A recent timestamp does not guarantee a newly acquired physical measurement.
- The integration does not provide a guaranteed real-time or operational-grade frequency feed.
- Each installation makes approximately 2,880 frequency API requests per day during continuous operation.
- Statnett's public API is used without authentication. Official request-rate limits have not been independently verified.
- API availability, response formats and access conditions may change.
- Statnett is explicitly identified as the frequency data source.

### Data-freshness diagnostics

Affected sensors expose attributes including:

- `data_time_utc`
- `data_age_minutes`
- `using_cached_data`
- `cache_age_minutes`
- `last_successful_update_utc`

The Nordic frequency sensor also exposes:

- `data_age_seconds`
- `measurement_time_utc`
- `update_interval_seconds`

Cached measurements are not new observations. They may temporarily appear as unchanged values in Home Assistant history and statistics.

Cache expiration is evaluated during data updates. ENTSO-E and Statnett measurement caches are held in memory and do not survive integration reloads or Home Assistant restarts.

## Install with HACS

1. Add `https://github.com/JojjeHA/svenska-kraftsystemet` as a custom **Integration** repository in HACS.
2. Install **Svenska kraftsystemet**, restart Home Assistant, and add the integration under **Settings → Devices & services**.
3. Enter an **ENTSO-E Transparency Platform API token**.
4. Starting with v0.1.20, Nordic grid frequency is included automatically through Statnett without a separate API key.
5. The Nord Pool UMM and measured nuclear-generation sensors are included automatically; neither source needs an additional key.
6. When upgrading to v0.1.20, the obsolete Fingrid API key is removed automatically from the active integration configuration. The ENTSO-E API token and unrelated settings are preserved. Existing frequency sensor and device identifiers are retained.

Back up Home Assistant before upgrading.

Requires **Home Assistant 2026.11.0 or newer**, internet access and an ENTSO-E API token. For upgrades and entity IDs, see [installation](docs/installation.md).

## Documentation

- [Installation, credentials and upgrades](docs/installation.md)
- [Sensors and calculations](docs/sensors.md)
- [Measured reactor generation: sources, attributes and limitations](docs/reactor-generation.md)
- [Nord Pool nuclear monitoring: capacity, outages and entities](docs/nuclear.md)
- [Swedish electricity system dashboard – production, power balance, flows and Nordic frequency](docs/grid-dashboard.md)
- [Nuclear dashboard – actual production and UMM information (complete YAML)](docs/nuclear-dashboard.md)
- [Strategic reserve dashboard – Karlshamn G2 (experimental)](docs/strategic-reserve-dashboard.md)
- [Installed-capacity utilization dashboard – v0.1.18](docs/installed-capacity-dashboard.md)
- [Data reliability, freshness and limitations](docs/data-and-limitations.md)
- [Changelog](docs/changelog.md)

## Development and automated testing

The repository includes an automated regression test suite executed through GitHub Actions on pushes and pull requests.

Version v0.1.20 has been validated against 176 automated regression test cases, including Statnett timestamp compatibility and configuration migration.

The suite covers:

- ENTSO-E group caching and expiration
- ENTSO-E data collection and synchronized national flows
- Statnett response validation and API error handling
- Frequency measurement age, cache fallback and recovery
- Independent Home Assistant data coordinators
- Sensor calculations, availability and diagnostic attributes
- Configuration migration and preservation of existing identifiers

Tests use simulated API responses and do not require external API credentials.

The current automated test environment uses Python 3.13 and Home Assistant 2025.11.3. Compatibility with newer supported Home Assistant versions requires additional verification.

To run the tests locally:

```bash
python -m pip install -r requirements-test.txt
python -m pytest -v
```

Test dependencies are intended for development only and are not installed as part of the integration.

## Support

[Issues and feature requests](https://github.com/JojjeHA/svenska-kraftsystemet/issues). Share Home Assistant version, integration version and relevant logs, but **never post API tokens or cookies**.

Sources: [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/), [Statnett](https://www.statnett.no/), [Nord Pool UMM](https://umm.nordpoolgroup.com/), [Vattenfall](https://karnkraft.vattenfall.se/) and [OKG](https://okg.se/). Licensed under [MIT](LICENSE).
