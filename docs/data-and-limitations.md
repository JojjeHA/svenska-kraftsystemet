# Data sources, reliability and limitations

## ENTSO-E production, consumption and flows

| Dataset | ENTSO-E document type |
|---|---|
| Actual generation per production type | A75 |
| Actual consumption | A65 |
| Physical cross-border flows | A11 |

ENTSO-E requests are scheduled every 15 minutes. Each normal cycle can issue up to 31 requests (4 generation, 5 consumption, and 22 physical-flow requests), with at most four concurrent requests. Transient failures such as HTTP 408/425/429/500/502/503/504/599 and network errors are retried (up to three attempts for generation, two for other datasets), with 30-second request timeouts.

To account for publication delays, a selected reporting timestamp begins about 45 minutes behind current time (rounded to a quarter hour) and may be searched backward in 15-minute intervals over up to six hours. The client prefers the newest timestamp with sufficiently complete national generation and consumption. Missing or ambiguous values may withhold national derived totals.

A previously complete ENTSO-E snapshot can be reused **in memory for less than 60 minutes** from its first successful collection; unchanged timestamps do not reset this age. It is not persisted across restarts. Snapshot data is not silently combined from different timestamps. Attributes include `data_time_utc`, `using_cached_data`, `cache_age_minutes` and `last_successful_update_utc`. Partial datasets can produce individually available sensors while national derived totals remain unavailable.

These are **reported, possibly delayed and revised data**, not a live real-time feed. The parser handles fixed (`A01`) and variable (`A03`) series. Even a complete-looking report can omit technology groups; the nationally reported generation total is not independently verified. Absent values do not establish zero generation. Reported generation minus consumption is *not* the same as physical net export.

## Fingrid frequency

Optional Fingrid Open Data dataset **177**, polled independently every **60 seconds**, needs its own API key. The sensor exposes Hz and source timestamps. Poll time and measurement time differ; unchanged measurements can recur across polls. A failed fetch or a reading older than five minutes becomes unavailable. This is not a continuously sampled frequency instrument.

## Nord Pool UMM – individual nuclear availability

Nord Pool UMM is polled independently every **30 minutes**, without an additional API key. It provides published **capacity and outage information, not measured reactor power output**. Data is filtered by Swedish area and production-unit fuel type. Installed-capacity reference values are provided for all six operating reactors; a validated UMM installed value can replace a reference and is persisted across restarts.

The client uses a moving event search window and requests up to **500 RSS items**. When this limit is reached, the snapshot is flagged as potentially truncated and active availability is withheld. **Fewer than 500 returned items is not evidence of an exhaustive feed**: old long-running events, records outside the window, revision changes or service limitations can still result in missing information. Active UMM messages are checked against their event start/end times, and newer revisions supersede older versions of the *same* message ID within the returned feed.

A reactor with no qualifying current UMM will have **unknown available capacity**, even if installed capacity is known. Installed capacity ≠ available capacity ≠ actual generation. A reported 0 MW available is distinct from a missing value. An event end time is a *published expectation*, and restart to full power may take additional time. UMM reports can be amended, dismissed or superseded.

Current limitations include potentially incomplete RSS coverage, multiple overlapping UMMs not being mathematically aggregated, a moving window that is not a full forward outage calendar, and Swedish local-market-time interpretation of UMM event dates (ambiguous clock changes may need refinement). An unreported or cancelled outage must not be interpreted as proof of full production. See [detailed nuclear documentation](nuclear.md).

## Operational limitations

Do not rely on any of these published, delayed or partial data feeds for safety, protective relays, automated switching, or energy-market trading decisions. A data request succeeding or an RSS item returning `Active` does not by itself prove an outage is occurring right now. Source outages may cause sensors to become unavailable.

## Possible future improvements

Individual measured nuclear-reactor generation if suitable data is available; more robust revision/overlap reconciliation and UMM pagination; verified nationally complete installed-generation capacity by power source; improved localization and diagnostics; configurable update intervals.
