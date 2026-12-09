
# Sensors and calculations

## ENTSO-E – reported electricity production

Production by type in Swedish zones SE1–SE4 uses the ENTSO-E A75 feed. Calculated national groups are **Kärnkraft (B14)**, **Vattenkraft (B11 + B12)**, **Vindkraft (B18 + B19)** and **Övrig produktion** (remaining reported categories), with production totals and shares.

The national total requires complete four-zone data and principal groups; unreported categories are never assumed zero. Other production types can be individually enabled in Home Assistant.

The normal selection starts about 45 minutes behind the present quarter-hour, searching backward within a six-hour window.

The corresponding source time is available as `data_time_utc`; do not confuse this with the fetch time.

From v0.1.19, repeated valid retrieval of the same reporting interval may renew its verification time without changing the original reporting timestamp.

## Consumption

Five MW sensors: SE1, SE2, SE3, SE4 and **Elförbrukning Sverige**.

National consumption is read independently from ENTSO-E rather than summed from zone readings.

Production and consumption have independent reporting timestamps and caches. A valid national consumption measurement does not necessarily mean that all bidding-zone consumption measurements are available.

## International physical flows

National **Export Sverige**, **Import Sverige** and **Nettoexport Sverige** are enabled.

Eleven international border pairs have individually configurable export, import and net sensors:

| Border |
|---|
| SE1–FI |
| SE1–NO4 |
| SE2–NO3 |
| SE2–NO4 |
| SE3–NO1 |
| SE3–FI |
| SE3–DK1 |
| SE4–DK2 |
| SE4–DE |
| SE4–PL |
| SE4–LT |

Internal Swedish flows are excluded.

Net export = export − import; a negative result indicates net import.

### Individual border sensors

Each border pair independently selects its newest common export/import reporting interval.

Both directions must contain valid measurements for the selected interval.

A missing reading is not treated as zero.

### National flow sensors – improved in v0.1.19

National import, export and net export use a separate synchronized snapshot containing valid readings for both directions across all 11 international border pairs.

The collector selects the newest complete common reporting interval from the existing ENTSO-E responses.

This means that national totals may have an older reporting timestamp than individual border sensors.

This is intentional and prevents calculations from combining measurements from different reporting intervals.

No additional ENTSO-E API requests are required.

If a complete common interval is temporarily unavailable, the last verified national snapshot may be retained within the applicable cache and measurement age limits.

Otherwise, the national flow sensors become unavailable.

## Production minus consumption

**Rapporterad produktion minus förbrukning** calculates the difference between reported national production and reported national consumption.

Both values must refer to the same reporting interval.

The sensor becomes unavailable when:

- National production data is incomplete or unavailable.
- National consumption data is unavailable.
- Production and consumption have different reporting timestamps.

The sensor exposes both source timestamps and independent cache status:

- `production_time_utc`
- `consumption_time_utc`
- `production_using_cached_data`
- `load_using_cached_data`

Reported production minus consumption and measured physical net export are different quantities and should not be assumed identical.

## ENTSO-E cache handling – v0.1.19

Independent in-memory caches are maintained for production, consumption, individual border pairs and synchronized national flows.

| Setting | Limit |
|---|---|
| Normal collection interval | 15 minutes |
| Cache fallback since last successful verification | Less than 60 minutes |
| Maximum reporting timestamp age | Six hours |

Repeated successful verification of the same reporting timestamp may renew the cache verification time.

Corrected measurements for the same reporting timestamp may be accepted.

Older measurements cannot replace a newer verified snapshot.

The original reporting timestamp is preserved during cache fallback.

The absolute measurement age limit applies even when the API repeatedly returns the same valid measurement.

Cache expiration is evaluated during collection cycles. The measurement caches do not survive integration reloads or Home Assistant restarts.

## Nine sensors – reported annual installed capacity (v0.1.18)

Five sensors on **Sveriges elsystem**, units MW:

| Sensor | Example entity ID |
|---|---|
| Rapporterad installerad effekt Kärnkraft | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_karnkraft` |
| Rapporterad installerad effekt Vattenkraft | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_vattenkraft` |
| Rapporterad installerad effekt Vindkraft | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_vindkraft` |
| Rapporterad installerad effekt Övrig produktion | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_ovrig_produktion` |
| Rapporterad installerad effekt Sverige totalt | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_sverige_totalt` |

Four **Nyttjandegrad av installerad effekt** sensors (%): Kärnkraft, Vattenkraft, Vindkraft and Övrig produktion, for example `sensor.sveriges_elsystem_nyttjandegrad_av_installerad_effekt_karnkraft`.

Utilization = `reported generation MW / reported installed MW × 100`.

These values are **indicative** because 14.1.B primarily reports larger units (around 100 MW and above) and is not guaranteed to include all Swedish production units.

Utilization can exceed 100% if the denominator omits smaller units.

Missing numerator/denominator results in unavailable, never assumed zero.

Capacity attributes:

- `reporting_year`
- `reported_unit_count`
- `capacity_scope: reported_units_only`
- `complete_national_capacity: false`
- `using_cached_data`
- `cache_age_hours`
- `last_successful_update_utc`
- Disclaimer

Utilization attributes include:

- `production_time_utc`
- `current_production_mw`
- `reported_installed_capacity_mw`
- `capacity_reporting_year`
- `indicative: true`

Capacity normally updates weekly, with a persistent same-year backup, **not** the short-lived in-memory measurement caches.

See the [installed-capacity dashboard](installed-capacity-dashboard.md).

## Statnett – Nordic grid frequency (v0.1.20)

**Nordisk nätfrekvens** is automatically included in all installations starting with v0.1.20.

Frequency is retrieved from Statnett without a separate API key, using an independent coordinator with 30-second polling.

The integration requests a three-minute time series from the public `Frequency/BySecond` endpoint and selects the latest published measurement.

The sensor reports frequency in Hz, retaining the full source measurement precision with a suggested display precision of two decimal places.

For example, a source measurement of 49.9876 Hz is displayed as 49.99 Hz without rounding the underlying sensor value.

Its source timestamp is separate from Home Assistant's update time.

### Collection and availability

| Setting | Value |
|---|---|
| Data source | Statnett |
| API endpoint | Frequency/BySecond |
| Normal polling interval | 30 seconds |
| Requested lookback | Three minutes |
| Request timeout | 15 seconds |
| Maximum measurement age | Five minutes |
| Suggested display precision | Two decimals |
| Persistent measurement cache | No |
| Separate API key | Not required |
| Cache fallback on permanent API errors | No |
| Cache fallback on temporary API errors | Yes, within the measurement age limit |

The last valid measurement may be retained during temporary API interruptions, subject to a maximum measurement age of five minutes.

The measurement age is calculated from the original source timestamp, not the most recent API request.

Repeated retrieval of the same measurement does not extend its maximum permitted measurement age.

Permanent API failures are not hidden by cached readings.

Older or future measurements cannot replace a valid newer measurement.

The integration validates the time-series structure, timestamps, sample interval, sample count and latest frequency value.

### Frequency-specific attributes

| Attribute | Description |
|---|---|
| `source` | Statnett |
| `measurement_start_utc` | Timestamp of the selected measurement |
| `measurement_time_utc` | Timestamp of the selected measurement |
| `published_at_utc` | Not provided by the source; null |
| `data_age_seconds` | Measurement age in seconds |
| `update_interval_seconds` | Configured polling interval of 30 seconds |
| `is_live` | False; guaranteed real-time measurement is not established |

The published time series may contain repeated frequency values.

A recent source timestamp does not guarantee that the value represents a newly acquired physical measurement.

The sensor is not a continuous second-by-second measurement or a safety instrument.

### Migration from Fingrid

Existing frequency sensor unique IDs and device identifiers are retained.

The obsolete Fingrid API key is removed automatically during configuration migration.

The former Fingrid-specific `dataset_id` attribute is no longer provided.

Existing templates that depend on Fingrid-specific attributes must be updated.

See [installation and migration](installation.md).

## Data-freshness and cache diagnostics

Affected ENTSO-E and Statnett sensors expose the following attributes:

| Attribute | Description |
|---|---|
| `data_time_utc` | Original reporting or measurement timestamp |
| `data_age_minutes` | Age of the measurement when attributes are evaluated |
| `using_cached_data` | Whether a previously verified measurement is retained as a fallback |
| `cache_age_minutes` | Time since the last successful verification during cache fallback |
| `last_successful_update_utc` | Time of the last successful verification |
| `source` | Data provider |
| `is_live` | Whether the data represents a live measurement |
| `note` | Additional information about reporting or cache status |

ENTSO-E sensors also expose `data_group` to identify their underlying data group.

### Example – successfully verified ENTSO-E measurement

```yaml
data_group: border_flows_total
data_time_utc: "2026-12-07T11:00:00+00:00"
data_age_minutes: 60.0
using_cached_data: false
cache_age_minutes: 0.0
last_successful_update_utc: "2026-12-07T12:00:00+00:00"
source: ENTSO-E Transparency Platform
is_live: false
```

The measurement is 60 minutes old, but the API retrieval and verification were successful.

### Example – retained ENTSO-E measurement

```yaml
data_group: border_flows_total
data_time_utc: "2026-12-07T11:00:00+00:00"
data_age_minutes: 75.0
using_cached_data: true
cache_age_minutes: 15.0
last_successful_update_utc: "2026-12-07T12:00:00+00:00"
source: ENTSO-E Transparency Platform
is_live: false
```

The original measurement is now 75 minutes old and has been retained following a temporary data interruption.

The reporting timestamp has not changed.

### Example – retained Statnett measurement

```yaml
data_time_utc: "2026-12-07T12:00:00+00:00"
measurement_start_utc: "2026-12-07T12:00:00+00:00"
measurement_time_utc: "2026-12-07T12:00:00+00:00"
published_at_utc: null
data_age_minutes: 2.0
data_age_seconds: 120.0
using_cached_data: true
cache_age_minutes: 2.0
last_successful_update_utc: "2026-12-07T12:00:00+00:00"
source: Statnett
update_interval_seconds: 30
is_live: false
```

The last valid frequency measurement is retained within the five-minute measurement age limit.

All examples are illustrative.

### Interpreting sensor availability

An available sensor does not necessarily contain a recent measurement.

A sensor with `using_cached_data: false` may still contain delayed source data.

Always consider the original measurement timestamp, measurement age and cache status together.

Some combined sensors may not have a single successful verification timestamp.

Diagnostic ages are updated during sensor attribute evaluation and publication, not continuously.

Cached values may reduce gaps in Home Assistant history, but they are not new observations and may influence historical averages and long-term statistics.

See [data reliability and limitations](data-and-limitations.md).

## Nord Pool UMM – Swedish nuclear availability

Six reactors (Forsmark 1–3, Ringhals 3–4, Oskarshamn 3): five sensors per reactor plus a total installed-capacity sensor, **31 sensors** in all.

Values describe installed/available/unavailable MW, reported availability (%) and outage status.

Missing current UMM means unknown available capacity, not full availability.

See [nuclear details](nuclear.md).

## Measured reactor production – Vattenfall / OKG

Six measured generation sensors (`sensor.forsmark_1_aktuell_produktion`, etc.) plus four plant/Sweden totals, read independently every five minutes.

Missing constituent readings withhold dependent totals; a valid 0 MW remains 0 MW.

See [measured generation](reactor-generation.md) and the [nuclear dashboard](nuclear-dashboard.md).

## Karlshamn G2 strategic reserve

Three diagnostic sensors: Driftstatus, Kontrakterad effekt, Senaste G2-UMM.

Current contract status may be `Okänd`; UMM reports are not proof of actual activation.

See [reserve dashboard](strategic-reserve-dashboard.md).

## Existing entities and upgrades

The v0.1.19 cache and availability improvements do not introduce new sensor entities or change existing sensor unique IDs.

Version v0.1.20 replaces Fingrid with Statnett as the Nordic grid-frequency source.

Existing frequency sensor unique IDs and device identifiers are preserved.

Installations that did not previously configure Fingrid receive the Nordic grid-frequency sensor automatically.

Existing dashboards and automations referencing the frequency entity should continue to work without entity ID changes.

Custom templates using Fingrid-specific attributes must be reviewed.

The new diagnostic attributes are exposed through existing sensors.

Automations that depend on measurement freshness should evaluate the reporting timestamp and cache status rather than relying solely on sensor availability.
