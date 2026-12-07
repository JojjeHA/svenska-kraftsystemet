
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

## Fingrid – Nordic frequency

Optional Fingrid Open Data dataset 177 is polled every 60 seconds with a separate API key.

It is not a live second-by-second measurement. Source time is distinct from fetch time.

From v0.1.19, the last valid frequency measurement may be retained during temporary API interruptions, including connection failures, timeouts, rate limiting and selected temporary HTTP errors.

The maximum permitted measurement age is five minutes, measured from the original measurement period end.

- Cached readings retain their original measurement timestamp.
- Repeated successful retrieval of the same measurement does not extend its maximum permitted measurement age.
- Older or future measurements cannot replace a valid newer measurement.
- Authentication errors and permanent API failures are not hidden by cached readings.
- Measurements outside the permitted age range are unavailable.

Measurement age is checked during coordinator updates and sensor availability evaluation.

The Fingrid coordinator operates independently of ENTSO-E and other data sources.

## Data-freshness diagnostics

From v0.1.19, affected ENTSO-E and Fingrid sensors expose the following diagnostic attributes:

| Attribute | Meaning |
|---|---|
| `data_time_utc` | Original reporting or measurement timestamp |
| `data_age_minutes` | Age of the original measurement when attributes are evaluated |
| `using_cached_data` | Whether a previously verified snapshot is being retained as a fallback |
| `cache_age_minutes` | Time since the last successful verification during cache fallback |
| `last_successful_update_utc` | Time when the snapshot was last successfully verified |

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

ENTSO-E and Fingrid measurement caches are held in memory and do not survive integration reloads or Home Assistant restarts.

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

The v0.1.19 development introduces automated regression tests covering ENTSO-E caching, data collection, synchronized national flows, Fingrid response validation, Home Assistant coordinators and sensor availability.

Tests verify cache expiration, measurement age limits, timestamp integrity, recovery after temporary failures and rejection of incomplete national flow snapshots.

The initial test suite contains 136 test cases and is executed through GitHub Actions.

Tests use simulated API responses without external API credentials.

Automated tests do not guarantee external API availability, complete source coverage or correct behavior under every real-world operating condition.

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
