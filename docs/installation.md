
# Installation and setup

## Requirements

- Home Assistant **2026.11.0** or later and internet access
- ENTSO-E Transparency Platform account and REST API token (**required**)
- Optional Fingrid Open Data API key for Nordic grid frequency
- Optional HACS installation
- Optional dashboard cards: [button-card](https://github.com/custom-cards/button-card) for the four dashboard examples. **Bar Card is not required** for these examples.

Nord Pool UMM **and** measured nuclear reactor production from Vattenfall/OKG require **no additional API key**.

## ENTSO-E API token

Register on the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/), verify the account, request REST API access according to its current instructions and generate a security token after approval.

Keep this token secret; **never share it in issues, screenshots, messages or logs**.

## Install via HACS

1. In HACS, add `https://github.com/JojjeHA/svenska-kraftsystemet` as a custom repository of type **Integration**.
2. Download **Svenska kraftsystemet** and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**.
4. Select **Svenska kraftsystemet**, enter the ENTSO-E token and finish setup.
5. The integration creates the **Sveriges elsystem** device and ENTSO-E entities. Initial API collection runs in the background.

## Upgrading the integration

Before upgrading, make a full Home Assistant backup.

Install the desired integration version through HACS and restart Home Assistant.

Existing entity unique IDs are preserved by the v0.1.19 cache and availability improvements. Do not delete and recreate existing entities.

### Upgrade to v0.1.19 – improved sensor availability

The upcoming v0.1.19 improves sensor availability during temporary API interruptions and asynchronous ENTSO-E reporting.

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

HACS menu labels may differ between versions.

### Returning to a stable release

If a beta release causes problems:

1. Open Svenska kraftsystemet in HACS.
2. Select the latest stable version using the available version selection or redownload option.
3. Download the stable version.
4. Restart Home Assistant.
5. Verify integration operation.

Do not remove the integration or delete existing entities as a first troubleshooting step.

If necessary, restore the Home Assistant backup created before upgrading.

### Upgrade to v0.1.18 – installed capacity and independent ENTSO-E data groups

Version **v0.1.18** is the current stable release.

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

## Fingrid frequency – optional

1. Obtain a key from [Fingrid Open Data](https://data.fingrid.fi/).
2. Open **Settings → Devices & services → Svenska kraftsystemet → Configure**.
3. Enter the optional Fingrid API key.
4. The integration reloads and creates **Nordisk nätfrekvens**.

A blank password field when reopening the dialog retains a saved key; submitting an empty field does not clear it in the current options flow.

Frequency is polled every 60 seconds from dataset 177.

Failures do not stop ENTSO-E or nuclear updates.

From v0.1.19, the last valid frequency measurement may be retained during temporary API interruptions, subject to a maximum measurement age of five minutes.

Authentication errors and permanent API failures are not hidden by cached readings.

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

Development and test dependencies are not required for normal integration operation.

## Optional sensors

Some production-type and individual interconnector sensors are disabled by default.

Under **Settings → Devices & services**, select the integration and **Sveriges elsystem**, show disabled entities, then enable the desired ones.

## Troubleshooting sensor availability

A sensor becoming unavailable does not necessarily indicate an integration error.

External data may be delayed, incomplete, inconsistent or temporarily unavailable.

### Check the measurement timestamp

Open the affected sensor in Home Assistant and inspect its attributes.

From v0.1.19, affected ENTSO-E and Fingrid sensors expose:

- `data_time_utc`
- `data_age_minutes`
- `using_cached_data`
- `cache_age_minutes`
- `last_successful_update_utc`

A sensor with `using_cached_data: true` is retaining a previously verified measurement.

A sensor with `using_cached_data: false` may still contain delayed source data.

The original measurement timestamp is preserved during cache fallback.

### Check the data source

ENTSO-E provides generation, consumption and international physical power flows.

Fingrid provides optional Nordic grid frequency.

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
