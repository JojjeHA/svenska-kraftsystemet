# Data sources, reliability and limitations

## ENTSO-E production, consumption and flows

| Dataset | ENTSO-E document type |
|---|---|
| Actual generation per production type | A75 |
| Actual consumption | A65 |
| Physical cross-border flows | A11 |

ENTSO-E requests are scheduled every 15 minutes. Each normal cycle can issue up to 31 requests (4 generation, 5 consumption, 22 physical-flow requests), with at most four concurrent requests. Transient failures including HTTP 408/425/429/500/502/503/504/599 and network errors are retried (up to three attempts for generation, two for other datasets), with 30-second request timeouts.

A reporting timestamp is selected starting about 45 minutes behind the present quarter-hour and searching backward in 15-minute increments over up to six hours, preferring the newest sufficiently complete generation/consumption snapshot. Missing data may withhold totals.

The last complete snapshot can be reused **in memory for less than 60 minutes** from the initial successful fetch; repeatedly reading the same timestamp does not reset this age. Partial datasets may still expose individual readings. Attributes include `data_time_utc`, `using_cached_data`, `cache_age_minutes` and `last_successful_update_utc`.

ENTSO-E's figures are **reported, potentially delayed or revised**, not a real-time meter. Fixed (`A01`) and variable (`A03`) series are parsed. An omitted category is not proof of zero output. Reported production minus consumption is not identical to physical net export.

## Fingrid frequency

Optional Fingrid Open Data dataset **177** is polled independently every 60 seconds and needs its own key. Published measurement timestamps can differ from fetch time. A failed poll or a measurement older than five minutes causes the sensor to become unavailable. It is not a live second-by-second frequency instrument.

## Nord Pool UMM – nuclear capacity and outage information

Nord Pool UMM is polled independently every **30 minutes**, without an extra key. It supplies disclosures of available/installed capacity and outages — **not measured MW output**. Reference installed-capacity figures are available for six reactors; validated UMM values can supersede references and persist across restarts.

The RSS search uses a moving event window with a cap of **500 items**. Reaching this cap flags potential truncation and withholds active availability. Even fewer than 500 does not prove exhaustive coverage. Latest revisions of messages are considered only within the returned feed. Qualifying active messages must also cover the current event time.

No qualifying UMM results in **unknown available capacity**, not 100% availability. A stated 0 MW differs from a missing value. Published event end times can change. Multiple overlapping UMMs are not mathematically aggregated; newer reports may supersede or cancel earlier ones. Swedish market-time handling near daylight-saving changes can be ambiguous.

## Vattenfall and OKG – measured nuclear reactor output

Added in **v0.1.16**, the independent production coordinator fetches actual MW readings for **Forsmark 1–3 and Ringhals 3–4 from Vattenfall HTML** and **Oskarshamn 3 from OKG JSON** every **five minutes**.

Each source reading includes an **actual measurement timestamp**. Readings older than **30 minutes** or more than **3 minutes in the future** are rejected. OKG publication and measurement timestamps are also checked for consistency. Fetch errors are isolated by plant: one failed source should not suppress other plants' measured output. The aggregate for a plant or Sweden is withheld whenever one of its required reactor readings is missing or stale. A genuine 0 MW is valid and distinct from unavailable data.

Vattenfall's website initially returned **HTTP 403 Forbidden** to default automated requests; the beta.2 fix adds browser-compatible HTTP headers. Because these are published websites **rather than documented, contracted APIs**, site design, access controls, data formats or availability can change without warning. The integration does not promise that headers will remain sufficient. No browser cookie or session is required in the current implementation.

Individual measured output and ENTSO-E's Swedish aggregate `B14` nuclear power may differ because of publication times, reporting coverage, and the underlying measurement methodology. Source timestamps must be checked before treating any power output as current. See [measured reactor generation](reactor-generation.md).

## Operational limitations

Do **not** use any of these published, delayed or partial feeds for safety systems, protective relays, automated power switching, or operational energy trading. A successful HTTP response does not guarantee current or correct data.

## Possible future improvements

More robust UMM revision/overlap handling and pagination; independently verified installed capacity by generation type; localized diagnostics and configurable refresh intervals; evaluation of documented stable operator interfaces for measured nuclear generation.
