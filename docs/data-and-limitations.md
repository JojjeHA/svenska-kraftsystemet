
# Data sources, reliability and limitations

## ENTSO-E generation, load and cross-border physical flows

| Dataset | Document type | Refresh |
|---|---|---|
| Actual generation by production type | A75 | 15 minutes |
| Actual consumption | A65 | 15 minutes |
| Physical cross-border flows | A11 | 15 minutes |

Normal requests cover four Swedish bidding zones for generation, Sweden and its four zones for load, and 11 international border pairs in both directions. Each request can fail or arrive late. Requests have a 30-second timeout, bounded concurrency and selective retry of temporary errors.

The collector independently finds the newest complete national production timestamp and newest valid national load timestamp. Every international border pair also selects its own newest common export/import timestamp.

ENTSO-E's 15-minute reporting intervals can therefore differ between groups, especially during reporting disruption.

### Independent group caches

From v0.1.19, independent in-memory caches are maintained for:

- National production
- National consumption and associated bidding-zone consumption
- Each international border pair
- Synchronized national import and export

A previously verified snapshot may be retained during temporary data interruptions, subject to two independent limits:

| Limit | Maximum age |
|---|---|
| Time since last successful verification | Less than 60 minutes |
| Absolute age of the reporting timestamp | Six hours |

Repeated valid measurements with the same reporting timestamp may renew the verification time. Corrected values for the same timestamp may also be accepted.

Older measurements cannot replace a newer verified snapshot. Repeated verification never changes the original reporting timestamp or bypasses the absolute measurement age limit.

Once the applicable cache or measurement age limit is exceeded, the snapshot is rejected at the next collection cycle unless valid replacement data is available.

Missing readings are never treated as 0 MW.

### Synchronized national power flows

From v0.1.19, national import, export and net export use an independent synchronized snapshot.

The collector searches for the newest common reporting interval containing valid readings for both directions across all 11 international border pairs.

Individual border sensors may display newer measurements than the national totals. This is intentional and prevents national calculations from mixing different reporting intervals.

The synchronized national snapshot is derived from existing API responses and does not require additional ENTSO-E requests.

If no complete common interval is available, a previously verified national snapshot may be retained within the applicable cache and measurement age limits. Otherwise, national flow sensors become unavailable.

### Production and consumption balance

Derived production minus consumption continues to require the same source quarter-hour for both groups.

Production and consumption values from different reporting timestamps are never combined into a power-balance result.

The balance sensor exposes separate diagnostic attributes:

- `production_time_utc`
- `consumption_time_utc`
- `production_using_cached_data`
- `load_using_cached_data`

Its `last_successful_update_utc` may be null because production and consumption are independently verified.

These are reported ENTSO-E figures, not an instant grid meter or a guaranteed complete picture of physical operation.

XML may include fixed and variable-resolution series. Physical net export and reported production minus consumption are conceptually different quantities.

## ENTSO-E 14.1.B – reported annual installed generation capacity

A separate annual production-unit query (`documentType=A71`, `processType=A33`) obtains reported installed MW for SE1–SE4, grouped as nuclear, hydro, wind and other. The integration checks the four-zone data independently from the 15-minute feed, normally **every seven days**.

A complete current-year snapshot is saved across Home Assistant restarts. It can be reused on transient errors, but **never after the reporting year changes**. The year transition is checked daily at 00:01 local time.

ENTSO-E 14.1.B generally covers larger production units (typically around **100 MW and above**); smaller units can sometimes appear, but coverage is **not complete**.

Displayed reported installed capacity may therefore be less than the true installed national capacity.

The four utilization sensors compute `reported generation MW / reported installed capacity MW × 100` and are **indicative** only.

The percentage may exceed 100% because numerator and denominator have different reporting scope; this does not prove a physical impossibility.

The current production measurement and annual installed capacity are also from different update schedules.

See [sensor details](sensors.md) and [dashboard](installed-capacity-dashboard.md).

## Statnett – Nordic grid frequency

Starting with v0.1.20, Nordic grid frequency is retrieved automatically from Statnett without a separate API key.

### Data collection

| Parameter | Value |
|---|---|
| API endpoint | Frequency/BySecond |
| Polling interval | 30 seconds |
| Requested lookback | Three minutes |
| Expected time-series interval | One second |
| Request timeout | 15 seconds |
| Maximum measurement age | Five minutes |
| Suggested display precision | Two decimals |

The integration uses the following endpoint:

`https://driftsdata.statnett.no/restapi/Frequency/BySecond`

The latest published frequency value is selected from the returned time series. The integration does not calculate an average of the returned measurements.

The full source measurement precision is retained. The suggested two-decimal display precision does not round the underlying sensor value.

The integration validates:

- Response structure and measurement timestamps.
- Expected time-series interval of 1000 milliseconds.
- Consistency between the measurement count and the reported time range.
- Numeric and finite latest frequency value.
- Latest frequency value within the validation bounds of 45–55 Hz.
- Measurement age and chronological consistency.

The frequency validation bounds are technical data-integrity checks, not operational safety limits.

### Measurement freshness

Source time is distinct from fetch time.

The published time series may contain repeated frequency values across consecutive timestamps.

A one-second time-series interval does not establish that the source acquires a new physical measurement every second.

A recent source timestamp therefore does not guarantee a newly acquired physical measurement.

The integration does not provide a guaranteed real-time or operational-grade frequency feed.

The source does not provide a separate publication timestamp in the response used by the integration.

### Cache fallback and error handling

The last valid frequency measurement may be retained during temporary API interruptions, including connection failures, timeouts, rate limiting and selected temporary HTTP errors.

The maximum permitted measurement age is five minutes, measured from the original source timestamp.

- Cached readings retain their original measurement timestamp.
- Repeated successful retrieval of the same measurement does not extend its maximum permitted measurement age.
- Older or future measurements cannot replace a valid newer measurement.
- Permanent API failures are not hidden by cached readings.
- Measurements outside the permitted age range are unavailable.

Measurement age is checked during coordinator updates and sensor availability evaluation.

The Statnett coordinator operates independently of ENTSO-E and other data sources.

### External API limitations

The normal 30-second polling interval corresponds to approximately 2,880 requests per day for each continuously running installation.

Statnett's public API is used without authentication. Official request-rate limits have not been independently verified.

HTTP 429 responses are treated as temporary API failures. The integration does not currently implement explicit Retry-After header handling.

The integration depends on the availability and continued accessibility of the external Statnett endpoint.

The endpoint structure, access requirements, rate limits and data availability may change.

No guaranteed service availability or measurement latency is assumed.

## Data-freshness diagnostics

Affected ENTSO-E and Statnett sensors expose the following diagnostic attributes:

| Attribute | Meaning |
|---|---|
| `data_time_utc` | Original reporting or measurement timestamp |
| `data_age_minutes` | Age of the original measurement when attributes are evaluated |
| `using_cached_data` | Whether a previously verified snapshot is being retained as a fallback |
| `cache_age_minutes` | Time since the last successful verification during cache fallback |
| `last_successful_update_utc` | Time when the snapshot was last successfully verified |

The Statnett frequency sensor additionally exposes:

| Attribute | Meaning |
|---|---|
| `data_age_seconds` | Age of the original frequency measurement in seconds |
| `measurement_time_utc` | Original timestamp of the selected frequency measurement |
| `update_interval_seconds` | Configured polling interval |
| `published_at_utc` | Null because a separate publication timestamp is not provided |
The original reporting timestamp is never renewed by cache fallback.

A successfully retrieved measurement may still be delayed. Therefore, `using_cached_data: false` does not necessarily mean that the measurement is recent.

Always consider both measurement age and cache status when interpreting a sensor value.

Some combined sensors may not have a single successful verification timestamp.

Diagnostic ages are updated when sensor attributes are evaluated and published. They are not continuously running timers.

## Home Assistant history and statistics

Bounded cache fallback is intended to reduce unnecessary gaps in historical graphs during temporary data interruptions.

A retained measurement is not a new observation. Home Assistant may continue recording or using the unchanged value until fresh data becomes available or the sensor becomes unavailable.

This can influence historical graphs, averages and long-term statistics.

The integration does not interpolate missing measurements or reconstruct historical data.

ENTSO-E and Statnett measurement caches are held in memory and do not survive integration reloads or Home Assistant restarts.

The Statnett frequency sensor retains the full source measurement precision for Home Assistant history and statistics. The suggested two-decimal display precision affects presentation rather than the underlying measurement.

The separate annual installed-capacity cache is persistent and follows its own reporting-year validity rules.

## Nord Pool UMM – nuclear power and reserve

Nord Pool nuclear UMM reports are polled independently every **30 minutes** and contain reported capacity and outages, **not measured generation**.

Six reactor references may be used for installed capacity. A missing qualifying UMM does not establish 100% availability.

RSS windows and result limits can omit records; latest revisions and published end times may be changed.

See [nuclear UMM details](nuclear.md).

Experimental Karlshamn G2 reserve monitoring uses a separate **five-minute** Nord Pool UMM collector.

Its 330 MW contractual capacity is **not actual measured generation**.

The current diagnostics cannot reliably classify physical reserve activation; an UMM message alone must not trigger an assumed active state.

See [reserve dashboard](strategic-reserve-dashboard.md).

## Vattenfall and OKG – measured nuclear reactor generation

Six individual reactor power readings are read from public Vattenfall/OKG website information independently every five minutes.

Readings older than 30 minutes or more than 3 minutes in the future are rejected.

Published websites can change structure or deny automated requests, including HTTP 403.

A genuine zero MW is kept as zero; incomplete plant/national totals are unavailable.

See [reactor generation](reactor-generation.md).

## Automated regression testing

Automated regression testing was introduced in v0.1.19 and extended in v0.1.20 to cover the transition from Fingrid to Statnett.

The test suite covers:

- ENTSO-E group caching and expiration.
- ENTSO-E data collection and synchronized national flows.
- Statnett response structure and frequency validation.
- Temporary and permanent API error handling.
- Measurement age limits and timestamp integrity.
- Bounded frequency cache fallback and recovery.
- Independent operation of ENTSO-E and Statnett coordinators.
- Sensor calculations, availability and diagnostic attributes.
- Preservation of existing frequency sensor and device identifiers.
- Configuration migration and removal of obsolete Fingrid credentials.
- Preservation of ENTSO-E credentials and unrelated configuration settings.

Tests are executed through GitHub Actions and use simulated API responses without external API credentials.

The automated test environment uses Python 3.13 and Home Assistant 2025.11.3.

Compatibility with newer supported Home Assistant versions requires additional verification.

Automated tests do not guarantee external API availability, complete source coverage or correct behavior under every real-world operating condition.

The effects of cache fallback on Home Assistant Recorder history and long-term statistics are not currently covered by automated regression tests.

## Operational safety

These information feeds can be incomplete, revised, delayed or unavailable.

**Do not use them for protective relays, electrical safety functions, operational generation switching, reserve dispatch decisions or automated energy trading.**

## Future improvements

- Better coverage and verification of smaller production units.
- Richer per-group fetch diagnostics.
- More robust UMM revision and pagination handling.
- Evaluation of documented operator APIs.
- Continued expansion of automated regression tests.
- Verification of cache behavior in Home Assistant history and long-term statistics.
