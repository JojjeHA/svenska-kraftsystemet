# Installation and setup

## Requirements

- Home Assistant **2026.11.0** or later and internet access
- ENTSO-E Transparency Platform account and REST API token (**required**)
- Optional HACS installation
- Optional dashboard cards: [button-card](https://github.com/custom-cards/button-card) for the four dashboard examples. **Bar Card is not required** for these examples.

Starting with v0.1.20, Nordic grid frequency from Statnett is included automatically.

Statnett, Nord Pool UMM and measured nuclear reactor production from Vattenfall/OKG require **no additional API key**.

## ENTSO-E API token

Register on the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/), verify the account, request REST API access according to its current instructions and generate a security token after approval.

Keep this token secret; **never share it in issues, screenshots, messages or logs**.

## Install via HACS

1. In HACS, add `https://github.com/JojjeHA/svenska-kraftsystemet` as a custom repository of type **Integration**.
2. Download **Svenska kraftsystemet** and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**.
4. Select **Svenska kraftsystemet**, enter the ENTSO-E token and finish setup.
5. The integration creates the **Sveriges elsystem** device and ENTSO-E entities. Initial API collection runs in the background.
6. Starting with v0.1.20, the **Nordisk nätfrekvens** device and frequency sensor are created automatically.

No separate frequency API key or configuration step is required.

## Upgrading the integration

Before upgrading, make a full Home Assistant backup.

Install the desired integration version through HACS and restart Home Assistant.

Existing entity unique IDs are preserved. Do not delete and recreate existing entities.

### Upgrade to v0.1.20 – Statnett Nordic grid frequency

Version v0.1.20 replaces Fingrid Open Data with Statnett as the Nordic grid-frequency source.

The main improvements are:

- Automatic Nordic grid frequency for all installations.
- No separate frequency API key.
- Independent polling every 30 seconds.
- Latest published measurement instead of an average of the returned time series.
- Full source measurement precision retained, with two-decimal suggested display precision.
- Measurement-age diagnostics in seconds.
- Bounded cache fallback with a maximum measurement age of five minutes.
- Automatic configuration migration from version 1 to version 2.

During the upgrade, Home Assistant automatically migrates the existing integration configuration.

The migration:

- Preserves the ENTSO-E API token.
- Preserves unrelated configuration data and options.
- Removes the obsolete Fingrid API key from the active integration configuration.
- Preserves the configuration entry identity.
- Retains the existing frequency sensor unique ID and device identifier.

Users who previously enabled Fingrid should retain their existing frequency entity and associated history.

Users who did not configure Fingrid receive the Nordic grid-frequency sensor automatically.

Existing dashboards and automations referencing the frequency entity should continue to work without entity ID changes.

Custom templates that reference Fingrid-specific attributes, such as `dataset_id`, must be updated.

The frequency sensor now reports `source: Statnett`.

Existing manually configured dashboards are not automatically updated by HACS. Update the frequency data-source labels from Fingrid to Statnett or use the updated [grid dashboard YAML](grid-dashboard.yaml).

If a custom display precision has previously been selected in Home Assistant, it may need to be adjusted manually to two decimals.

No new runtime dependencies are required.

**Important:** Configuration version 2 is not backward-compatible with older integration versions that expect configuration version 1. Keep a backup created before upgrading.

### Upgrade to v0.1.19 – improved sensor availability

Version v0.1.19 improves sensor availability during temporary API interruptions and asynchronous ENTSO-E reporting.

The main improvements are:

- Independent synchronized national import, export and net-flow snapshots.
- Improved ENTSO-E cache verification and measurement age handling.
- Bounded Fingrid cache fallback during temporary API interruptions.
- Additional data-freshness diagnostic attributes.
- Automated regression testing through GitHub Actions.

No additional API keys, configuration changes or runtime dependencies are required for these improvements.

Existing dashboards and automations do not require entity ID changes.

Measurement caches are held in memory and do not survive integration reloads or Home Assistant restarts.

After restarting, allow the independent coordinators to complete their initial data collection.

See [sensor details](sensors.md) and [data reliability and limitations](data-and-limitations.md).

### Installing a beta release

Beta releases are intended for testing and may contain unresolved issues.

To install a published beta release through HACS:

1. Make a full Home Assistant backup.
2. Open Svenska kraftsystemet in HACS.
3. Enable beta or pre-release versions if required by your HACS version.
4. Select the desired beta version using the available version selection or redownload option.
5. Download the selected version.
6. Restart Home Assistant.
7. Verify sensor availability, reporting timestamps and integration logs.

After upgrading to v0.1.20, also verify:

- Existing ENTSO-E sensors remain operational.
- The Nordic frequency sensor reports Statnett as its source.
- Existing frequency entity IDs and historical data are retained.
- The frequency sensor updates approximately every 30 seconds.
- Frequency is displayed with two decimals unless a custom display precision is configured.
- The obsolete Fingrid configuration option is no longer available.

HACS menu labels may differ between versions.

### Returning to a stable release

If a beta release causes problems and the configuration version is compatible with the desired stable release:

1. Open Svenska kraftsystemet in HACS.
2. Select the latest stable version using the available version selection or redownload option.
3. Download the stable version.
4. Restart Home Assistant.
5. Verify integration operation.

**Returning from v0.1.20 to v0.1.19 or earlier requires special care.**

Version v0.1.20 migrates the integration configuration to version 2 and removes the obsolete Fingrid credentials.

Downloading an older integration version through HACS does not automatically reverse this configuration migration.

Restore the Home Assistant backup created before upgrading if you need to return to a version that expects configuration version 1.

Do not manually edit Home Assistant storage files.

Do not remove the integration or delete existing entities as a first troubleshooting step.

### Upgrade to v0.1.18 – installed capacity and independent ENTSO-E data groups

This version adds five reported installed-capacity sensors and four calculated indicative utilization sensors under **Sveriges elsystem**, based on ENTSO-E 14.1.B.

It uses the existing ENTSO-E token.

Annual capacity is collected independently, normally every seven days, persisted as a validated current-year snapshot across restarts, and invalidated on year rollover.

The 15-minute coordinator independently validates timestamps and caches for production, national consumption and each border-flow pair.

During ENTSO-E reporting disruptions, derived metrics deliberately become unavailable when their components have incompatible reporting times.

This is expected; do not assume unavailable represents 0 MW.

The [installed-capacity dashboard](installed-capacity-dashboard.md) is optional and requires `custom:button-card`.

Capacity figures cover only the units reported in 14.1.B; see [limitations](data-and-limitations.md).

### Upgrade to v0.1.16

The update adds measured-production readings for six reactors and four totals without replacing the 31 pre-existing UMM sensors.

Initial source polling occurs in the background.

If source access is denied, only the affected measured-production sensors and their dependent totals become unavailable.

Do **not** delete nuclear entities to correct their names.

Older betas may retain longer entity IDs such as `sensor.forsmark_2_installerad_effekt_forsmark_2`; use entity settings to change them if desired, and update manual dashboard YAML references.

### Experimental strategic reserve – v0.1.17

Stable v0.1.17 introduced a separate Karlshamn G2 UMM coordinator and three sensors: **Driftstatus**, **Kontrakterad effekt** and **Senaste G2-UMM**.

Its independent Nord Pool UMM requests run every five minutes and do not replace nuclear monitoring.

No additional key is required.

During the verified 2026–2027 contract period, **Driftstatus = Okänd** is intentional until actual reserve activation messages have been verified.

Outside the contract period, the sensor reports **Utanför avtalsperiod**.

Contracted 330 MW is *not* measured generation.

These experimental diagnostics must not be used for operational decisions.

See [Strategic reserve dashboard](strategic-reserve-dashboard.md).

## Statnett Nordic grid frequency – automatic

Starting with v0.1.20, Nordic grid frequency is retrieved automatically from Statnett.

No account, separate API key or additional configuration step is required.

The integration uses the public `Frequency/BySecond` endpoint with a three-minute lookback and independent polling every 30 seconds.

The latest published frequency measurement is selected from the returned time series.

The sensor retains the full source measurement precision and suggests a display precision of two decimals, for example **49.99 Hz**.

The original measurement timestamp is preserved.

During temporary API interruptions, the last valid measurement may be retained, subject to a maximum measurement age of five minutes.

Permanent API failures are not hidden by cached readings.

Frequency-source failures do not stop ENTSO-E or nuclear updates.

The published time series may contain repeated values. Recent source timestamps do not guarantee newly acquired physical measurements.

The integration does not provide a guaranteed real-time or operational-grade frequency feed.

## Nord Pool UMM and nuclear generation – automatic

Since v0.1.15, six reactor devices and a **Svensk kärnkraft** total device are automatically created with 31 Nord Pool UMM sensors.

UMM polling is independent every **30 minutes**.

Reported availability may be `unknown` even when installed capacity is known.

Since v0.1.16, each reactor device also gets **Aktuell produktion** (MW); four additional total-production sensors are registered on **Svensk kärnkraft**.

These read Vattenfall and OKG every **5 minutes**, separately from UMM.

A measured zero is distinct from missing data.

See [UMM details](nuclear.md), [measured production details](reactor-generation.md) and the [optional nuclear dashboard](nuclear-dashboard.md).

## Manual installation

Copy the directory `custom_components/svenska_kraftsystemet` into `/config/custom_components/svenska_kraftsystemet`, restart Home Assistant and configure the integration under **Settings → Devices & services**.

Keep all modules together.

When manually upgrading to v0.1.20, replace the integration directory with the complete new version rather than retaining obsolete Python modules.

Development and test dependencies are not required for normal integration operation.

## Optional sensors

Some production-type and individual interconnector sensors are disabled by default.

Under **Settings → Devices & services**, select the integration and **Sveriges elsystem**, show disabled entities, then enable the desired ones.

## Troubleshooting sensor availability

A sensor becoming unavailable does not necessarily indicate an integration error.

External data may be delayed, incomplete, inconsistent or temporarily unavailable.

### Check the measurement timestamp

Open the affected sensor in Home Assistant and inspect its attributes.

Affected ENTSO-E and Statnett sensors expose:

- `data_time_utc`
- `data_age_minutes`
- `using_cached_data`
- `cache_age_minutes`
- `last_successful_update_utc`

The Statnett frequency sensor additionally exposes:

- `data_age_seconds`
- `measurement_time_utc`
- `update_interval_seconds`

A sensor with `using_cached_data: true` is retaining a previously verified measurement.

A sensor with `using_cached_data: false` may still contain delayed source data.

The original measurement timestamp is preserved during cache fallback.

### Check the data source

ENTSO-E provides generation, consumption and international physical power flows.

Statnett provides Nordic grid frequency.

Nord Pool, Vattenfall and OKG provide separate nuclear and strategic-reserve information.

These data sources use independent coordinators. A failure affecting one source does not necessarily affect the others.

### Check derived sensor availability

National import, export and net export require a complete synchronized reporting interval across all international border pairs.

Reported production minus consumption requires matching production and consumption reporting timestamps.

Incomplete or incompatible measurements are not replaced with zero.

### Check Home Assistant logs

Open **Settings → System → Logs** and search for entries related to `svenska_kraftsystemet`.

When reporting an issue, include:

- Home Assistant version.
- Svenska kraftsystemet integration version.
- Affected sensor names or entity IDs.
- Approximate time and duration of the interruption.
- Relevant diagnostic attributes.
- Relevant log entries.
- Historical graph screenshots, if available.

Never include API tokens, passwords or other credentials.

Report reproducible problems through the [GitHub issue tracker](https://github.com/JojjeHA/svenska-kraftsystemet/issues).

## Important limitations

Cached measurements are not new observations and may influence historical graphs and long-term statistics.

The integration does not interpolate missing measurements.

Do not use the integration for electrical protection, safety-critical functions or operational decisions.

See [data reliability and limitations](data-and-limitations.md).
