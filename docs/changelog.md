# Version history

### v0.1.22 – Thread safety fix for the daily installed capacity check

The integration checks for a new reporting year every day at 00:01 local time. Home Assistant could block this check because the scheduled callback called `hass.async_create_task` from a worker thread.

- The scheduled callback now awaits `capacity_coordinator.async_request_refresh()` directly on the Home Assistant event loop.
- This resolves the thread safety `RuntimeError` and the associated warning that `DataUpdateCoordinator.async_request_refresh` was never awaited.
- The check still runs at 00:01 local time. Polling intervals, cache handling and entity IDs are unchanged.

No configuration or dashboard changes are required for this fix.

Thanks to the community member who reported the issue and provided detailed logs.

### v0.1.21 – Nuclear availability and outage reporting

Combine Nord Pool UMM notices with ENTSO-E reports for all six operating Swedish nuclear reactors. Measured generation from Vattenfall and OKG remains independent of reported availability.

#### ENTSO-E integration

- Reuse the existing ENTSO-E API key to retrieve production unit (A77) and generator (A80) reports for SE3.
- Match reports to reactors using production unit EIC codes.
- Apply the latest revision of each document and exclude cancelled and withdrawn reports.
- Follow changes in available capacity within a report and recheck upcoming changes before the regular 30-minute update when possible.

#### Availability and data quality

- Keep generator reports separate from reactor capacity to avoid double counting overlapping outages.
- Leave reactor capacity unknown when only a generator report is available.
- Flag conflicting reactor capacity values and withhold the disputed MW figures.
- Retain valid reports from one source when another source fails and flag incomplete coverage.
- Show “Ingen rapporterad driftbegränsning” only when the checks are complete and no active restriction was found. This status does not establish full availability.

#### Sensors and dashboard

- Preserve existing sensor unique IDs and device identifiers.
- Add source information, generator details and ENTSO-E diagnostics to reactor sensor attributes.
- Update the Swedish nuclear dashboard to distinguish reported outages, generator restrictions, conflicting reports and missing data.

#### Nuclear dashboard

- Show the estimated end of a Nord Pool outage or restriction in Swedish local time. For ENTSO-E reports, label the end of the reported interval and show generator end times separately.
- Refresh the countdown every minute without increasing API polling. If the reported time passes before the next update, show that the card is waiting for new information.
- Preserve the planned or unplanned outage label when the reactor has 0 MW available.
- Display the reason and additional remarks when available. Translate two known maintenance messages into Swedish and keep other messages in their original language.
- Keep the direct link to the Nord Pool notice when available.

**Dashboard upgrade**

Replace the existing card YAML manually with [nuclear-dashboard.yaml](nuclear-dashboard.yaml). The countdown requires a version of `custom:button-card` that supports `update_timer`. The timer shows when the reported interval ends. Actual production may resume earlier or later.

#### Automated regression testing

- Add 27 tests covering report parsing, revisions, overlapping outages, source failures and sensor behaviour.
- Expand the regression suite from 176 to 203 tests.

### v0.1.20 – Statnett Nordic grid frequency

Replace Fingrid Open Data with Statnett as the Nordic grid-frequency source, providing more frequent updates without requiring a separate API key.

#### Statnett integration

- Include Nordic grid frequency automatically in all installations.
- Remove the requirement for a separate frequency API key.
- Introduce an independent Statnett API client and frequency coordinator.
- Use the public Frequency/BySecond endpoint.
- Reduce the polling interval from 60 to 30 seconds.
- Request a three-minute measurement window with a 15-second request timeout.
- Select the latest published frequency measurement rather than averaging the returned time series.
- Retain the full source measurement precision with a suggested display precision of two decimals.
- Validate response structure, timestamps, measurement interval, sample count and frequency value.
- Support Unix timestamps represented as integers or integral floating-point values, matching the actual Statnett API response.
- Reject fractional, negative, non-finite and non-numeric timestamps.

#### Reliability and cache handling

- Retain bounded cache fallback during temporary API interruptions.
- Enforce a maximum measurement age of five minutes.
- Preserve the original measurement timestamp during cache fallback.
- Reject outdated, future and chronologically inconsistent measurements.
- Distinguish temporary API failures from permanent errors.
- Do not hide permanent API failures behind cached readings.
- Preserve independent operation of ENTSO-E, Statnett and other data sources.
- Log transitions into cache fallback and recovery to valid measurements.

#### Sensor diagnostics

- Change the frequency data source to Statnett.
- Introduce measurement-age diagnostics in seconds through data_age_seconds.
- Expose the configured polling interval through update_interval_seconds.
- Preserve existing measurement timestamps and cache diagnostic attributes.
- Remove the obsolete Fingrid-specific dataset_id attribute.
- Retain published_at_utc as null because the source does not provide a separate publication timestamp.
- Preserve the existing frequency sensor unique ID and device identifier.

#### Automatic configuration migration

- Increase the configuration entry version from 1 to 2.
- Automatically remove obsolete Fingrid credentials from configuration data and options.
- Preserve ENTSO-E credentials and unrelated configuration settings.
- Preserve the existing configuration entry identity.
- Remove the obsolete Fingrid configuration options.
- Automatically create the Nordic frequency sensor for installations that did not previously configure Fingrid.

Existing frequency entity identity and historical data retention have been verified during practical beta testing.

No additional runtime dependencies are introduced.

#### Automated regression testing

- Add Statnett API response validation tests.
- Add regression tests for integer and floating-point timestamp compatibility.
- Add frequency coordinator tests for measurement age, cache fallback and recovery.
- Update frequency sensor availability and diagnostic attribute tests.
- Verify two-decimal suggested display precision without rounding the underlying measurement.
- Verify preservation of existing sensor and device identifiers.
- Add configuration migration tests.
- Verify independent operation during both ENTSO-E and Statnett failures.
- Remove obsolete Fingrid-specific tests.
- Preserve existing ENTSO-E regression test coverage.

All 176 automated regression tests passed in the GitHub Actions test environment.

#### Practical verification

The Statnett integration has been tested in a running Home Assistant installation.

Verified during beta testing:

- Successful retrieval of published frequency measurements.
- Consistent 30-second polling intervals.
- Preservation of the existing frequency entity ID.
- Preservation of historical frequency data.
- Correct two-decimal presentation.
- Retention of the original source measurement precision.
- Correct measurement timestamps and data-age diagnostics.
- Stable operation during overnight testing without reported integration errors or warnings.

#### Documentation and dashboards

- Update README, installation instructions and sensor documentation.
- Document Statnett measurement freshness, cache behavior and API limitations.
- Update Swedish and English configuration strings.
- Update the Swedish electricity system dashboard data-source labels.
- Preserve the existing dashboard layout and frequency entity reference.
- Document configuration migration and rollback requirements.

Existing manually configured dashboards are not automatically updated by HACS. Users may update their dashboard data-source labels from Fingrid to Statnett or use the updated dashboard YAML.

#### Data sources and limitations

- Published frequency values may repeat across consecutive source timestamps.
- Recent source timestamps do not guarantee newly acquired physical measurements.
- The integration does not provide a guaranteed real-time or operational-grade frequency feed.
- Normal polling corresponds to approximately 2,880 Statnett API requests per day per continuously running installation.
- Statnett's public API is used without authentication.
- Official request-rate limits have not been independently verified.
- API availability, response formats and access conditions may change.
- Cached measurements may influence historical graphs and long-term statistics.
- The automated test environment uses Python 3.13 and Home Assistant 2025.11.3.
- Recorder and long-term statistics behavior have not been comprehensively tested.

#### Important upgrade and rollback information

Version v0.1.20 introduces configuration entry version 2.

Existing installations are migrated automatically without requiring additional configuration.

Returning to v0.1.19 or earlier may require restoring a Home Assistant backup created before upgrading.

Downloading an older integration version through HACS does not automatically reverse configuration migration.

Create a full Home Assistant backup before upgrading.
### v0.1.19 – Improved sensor availability and reliability

Stable release of v0.1.19-beta.1.

- Improved ENTSO-E and Fingrid cache handling during temporary API interruptions.
- Synchronized national import, export and net-flow calculations.
- Improved measurement age validation and data-freshness diagnostics.
- Introduced 136 automated regression tests.
- Updated documentation.

Real-world beta testing confirmed cache activation during temporary communication failures and correct rejection of outdated Fingrid measurements.

Existing entities, configurations and API requirements remain unchanged. No additional API requests or runtime dependencies are introduced.

No functional code changes compared with v0.1.19-beta.1.

Related issue: [#7](https://github.com/JojjeHA/svenska-kraftsystemet/issues/7).
### v0.1.19-beta.1 – Improved sensor availability and automated regression testing

Addresses [issue #7](https://github.com/JojjeHA/svenska-kraftsystemet/issues/7), investigating intermittent sensor unavailability and gaps in historical graphs.

#### ENTSO-E improvements

- Introduce an independent synchronized national snapshot for physical import, export and net export.
- Select the newest complete common reporting interval across all 11 international border pairs.
- Preserve independent reporting timestamps for individual border sensors.
- Derive synchronized national flows from existing API responses without additional ENTSO-E requests.
- Maintain independent caches for production, consumption, individual border pairs and synchronized national flows.
- Separate cache verification age from absolute measurement age.
- Permit repeated valid retrieval of the same reporting timestamp to renew its verification time.
- Accept corrected measurements for the same reporting timestamp.
- Prevent older measurements from replacing newer verified snapshots.
- Limit temporary cache fallback to less than 60 minutes since the last successful verification.
- Enforce an absolute reporting timestamp age limit of six hours.
- Preserve strict timestamp matching for reported production minus consumption.
- Never substitute missing measurements with zero.

#### Fingrid improvements

- Classify temporary and permanent API failures separately.
- Retain the last valid Nordic frequency measurement during temporary API interruptions.
- Enforce a maximum measurement age of five minutes.
- Preserve original measurement and publication timestamps during cache fallback.
- Reject older, outdated and future measurements as replacement readings.
- Do not hide authentication errors or permanent API failures behind cached readings.
- Log transitions into cache fallback and recovery to valid measurements.
- Preserve independent 60-second polling.

#### Sensor diagnostics

Expose improved data-freshness and cache diagnostics on affected existing sensors:

- `data_time_utc`
- `data_age_minutes`
- `using_cached_data`
- `cache_age_minutes`
- `last_successful_update_utc`

Preserve independent production and consumption timestamps and cache status on the derived power-balance sensor.

Existing sensor unique IDs are preserved. No new sensor entities, API credentials or runtime dependencies are required for these improvements.

#### Automated testing

Introduce a permanent automated regression test suite with 136 test cases:

| Test area | Test cases |
|---|---:|
| ENTSO-E group caching | 21 |
| ENTSO-E API and data collection | 18 |
| Fingrid API and response validation | 48 |
| Home Assistant coordinators | 22 |
| Sensor availability and diagnostics | 27 |
| Total | 136 |

- Test temporary API interruptions, cache expiration and recovery.
- Verify measurement age limits and timestamp integrity.
- Verify synchronized national flow calculations.
- Reject incomplete and ambiguous source measurements.
- Verify that valid zero values and negative net flows remain available.
- Verify that independent coordinators do not interfere with each other.
- Verify existing sensor unique IDs and diagnostic attributes.
- Execute automated tests on pushes and pull requests through GitHub Actions.
- Include Python syntax validation.
- Use Node.js 24-compatible GitHub Actions.
- Add an automated test status badge to the repository README.

All 136 initial regression tests passed in the automated test environment.

The current test environment uses Python 3.13 and Home Assistant 2025.11.3. Compatibility with newer supported Home Assistant versions requires additional verification.

Tests use simulated API responses and do not require external API credentials.

#### Documentation

- Update README with cache behavior and automated testing information.
- Document synchronized national power flows.
- Explain measurement age, cache age and verification timestamps.
- Add examples of sensor diagnostic attributes.
- Update the Swedish electricity system dashboard documentation.
- Add beta installation, rollback and troubleshooting instructions.
- Document limitations related to retained measurements, historical graphs and long-term statistics.

#### Beta limitations

- Live operation and historical behavior must be verified before stable release.
- Cached measurements are not new observations and may influence historical averages and long-term statistics.
- ENTSO-E and Fingrid measurement caches are held in memory and do not survive integration reloads or Home Assistant restarts.
- Cache expiration is evaluated during data updates; diagnostic ages are not continuously running timers.
- Delayed, incomplete or unavailable external data remains an upstream limitation.
- Automated regression tests do not guarantee continued external API availability.

### v0.1.18 – Stable: reported installed capacity and independent ENTSO-E data groups

- Introduce **nine ENTSO-E 14.1.B sensors**: reported installed generation capacity for nuclear, hydro, wind, other and Sweden total (MW), plus indicative utilization of the four group capacities (%).
- Fetch installed capacity independently from regular 15-minute production data; verify the annual four-zone snapshot, keep a persistently stored **same-year** result, normally refresh weekly and protect against year rollover.
- Independently validate and cache reporting timestamps for national generation, national consumption, and each of the 11 international border pairs. Cached snapshots expire after 60 minutes from a newly verified reporting timestamp; repeating old data does not renew cache.
- Do not combine different reporting times: production minus consumption requires matching timestamps; national export/import/net values require all border pairs from the same quarter-hour. Missing values are never replaced with zero.
- Add a dedicated capacity/utilization dashboard and more-info actions to the existing main, nuclear and reserve cards. Documentation is consolidated to link to canonical YAML instead of repeating stale code.
- Beta testing confirmed numerical readings for all nine capacity/utilization sensors, consistent national import/export/net calculations, and deliberate withholding of calculated power balance when production and consumption timestamps differed. Missing or delayed ENTSO-E source reports remain an upstream limitation, not permission to substitute zero or mix reporting times.
- Previous pre-release `v0.1.18b2` is preserved as a historical test build. The stable release is tagged `v0.1.18` and uses manifest version `0.1.18`.

### v0.1.17 – Stable: strategic reserve monitoring and dashboards

- Introduce experimental Karlshamn G2 strategic-reserve diagnostics as part of the stable integration.
- Add three sensors: reserve status, contracted capacity and latest matching Nord Pool UMM.
- Poll G2 UMM independently every five minutes without affecting nuclear monitoring.
- Track the verified 2026–2027 contract period and report `Utanför avtalsperiod` when no verified contract applies.
- Provide matching frosted-blue dashboard examples for the Swedish electricity system, nuclear generation and strategic reserve.
- Preserve existing sensor unique IDs and nuclear monitoring behavior.
- **Limitation:** Automatic classification of reserve activation, heightened readiness and minimum operation is not yet implemented. `Okänd` during the contract period is intentional. Published UMM data must not be interpreted as proof of activation.

### v0.1.17-beta.1 – Experimental strategic reserve monitoring

- Add independent Karlshamn G2 strategic-reserve diagnostics using Nord Pool UMM.
- Add three sensors: reserve status, contracted capacity and latest matching G2 message.
- Monitor SE4 UMM messages independently of nuclear data, with five-minute polling.
- Recognize the verified 2026–2027 contract period and display an explicit out-of-contract state.
- Add matching frosted-blue dashboard examples for the Swedish electricity system and strategic reserve.
- Reserve activation is not yet automatically classified; unknown status is intentional pending verified activation messages.

### v0.1.16 – Stable: actual reactor generation

- Add six actual reactor-production sensors (MW): Forsmark 1–3, Ringhals 3–4 and Oskarshamn 3.
- Add four aggregate actual-production sensors: Forsmark, Ringhals, Oskarshamn and all six Swedish reactors.
- Poll Vattenfall and OKG independently of ENTSO-E, Nord Pool UMM and Fingrid every five minutes.
- Validate source measurement times; reject readings older than 30 minutes or more than 3 minutes in the future.
- Distinguish measured 0 MW from unavailable data; only report plant/national totals when all constituent readings are valid.
- Include source URL, source name and measurement time as sensor attributes.
- Use browser-compatible request headers for Vattenfall to address 403 errors observed in beta.1.
- Update the optional blue nuclear dashboard to prioritize actual measured MW, while retaining Nord Pool UMM outage and capacity context.
- Keep existing ENTSO-E, Fingrid and Nord Pool entity unique IDs unchanged.
- **Limitations:** published Vattenfall/OKG website data can change structure, lag or become inaccessible; a successful beta test does not guarantee continued availability.

### v0.1.16-beta.2 – Vattenfall HTTP compatibility testing

- Adjust Vattenfall request headers after 403 Forbidden errors in beta.1.
- Verify that all six measured reactor readings appear in a Home Assistant test installation.

### v0.1.16-beta.1 – Initial measured-generation testing

- Add the independent reactor-generation coordinator, source parsers and ten sensors.
- Initial live test showed OKG worked while Vattenfall denied requests with HTTP 403.

### v0.1.15 – Stable: nuclear availability and Nordic frequency

- Introduce Nord Pool Urgent Market Message (UMM) retrieval for Swedish nuclear reactors with an independent 30-minute coordinator; no separate Nord Pool API key.
- Add five sensors per reactor (installed/available/unavailable MW, availability %, planned/unplanned outage status) for Forsmark 1–3, Ringhals 3–4 and Oskarshamn 3, plus national installed-capacity total: 31 new sensors.
- Add operator-published installed-capacity references; prefer validated UMM values and persist sourced capacity across restarts.
- Include outage period, reason, remarks, revision, source and clickable message URL.
- Distinguish missing capacity (`unknown`) from failed coordinator updates (`unavailable`); never infer 100% availability without a qualifying UMM.
- Correct nuclear entity naming while preserving unique IDs.
- Include earlier Fingrid Nordic-frequency functionality and ENTSO-E reliability work.
- Update documentation and add the original blue nuclear UMM dashboard.

### v0.1.15-beta.1 through beta.4 – Development testing

- Initial Nord Pool nuclear coordinator, sensor devices and 31 entities.
- Add installed-capacity reference fallbacks and source information.
- Fix repeated reactor names; distinguish unknown values from unavailable data.

### v0.1.14 – Previous stable release

- Earlier ENTSO-E and Fingrid improvements, preceding Nord Pool nuclear work.

### v0.1.12 – Pre-release (Nordic grid frequency)

- Add optional Fingrid key configuration using Configure / Options Flow.
- Add frequency retrieval from Fingrid dataset 177 in an independent 60-second coordinator.
- Add Nordisk nätfrekvens (Hz), measurement/publication timestamps and stale-data checks.
- Preserve ENTSO-E unique IDs; include optional SVG gauge dashboard.

### v0.1.11 – Stable release

- Consolidate reliability improvements from v0.1.6–v0.1.10; documentation updates.

### v0.1.10 (pre-release)

- Retry transient HTTP 599; increase timeout from 20 to 30 seconds; reduce unchanged complete timestamp log severity.

### v0.1.9 (pre-release)

- Require main national generation groups before national totals and shares; cache last complete snapshot for under 60 minutes without age reset.

### v0.1.8 (pre-release)

- Introduce in-memory complete-data fallback.

### v0.1.7 (pre-release)

- Improve failed request/incomplete snapshot diagnostics.

### v0.1.6 (pre-release)

- Add selective retries.

### v0.1.5

- First stable release with grouped generation sensors and percentage shares; 15-minute updates, optional dashboard example.

### v0.1.4 (pre-release)

- Restore partial-data availability; improve diagnostics.

### v0.1.3 (pre-release)

- Grouped production shares and common-time selection.

### v0.1.2

- Move initial data collection to a background task; bounded parallel API requests.

### v0.1.1

- Disable infrequent categories and individual border readings by default; preserve IDs and preferences; add branding.

### v0.1.0

- Initial experimental ENTSO-E integration.
