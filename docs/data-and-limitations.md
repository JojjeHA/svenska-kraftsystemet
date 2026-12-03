# Data sources, reliability and limitations

## ENTSO-E generation, load and cross-border physical flows

| Dataset | Document type | Refresh |
|---|---|---|
| Actual generation by production type | A75 | 15 minutes |
| Actual consumption | A65 | 15 minutes |
| Physical cross-border flows | A11 | 15 minutes |

Normal requests cover four Swedish bidding zones for generation, Sweden and its four zones for load, and 11 international border pairs in both directions. Each request can fail or arrive late. Requests have a 30-second timeout, bounded concurrency and selective retry of temporary errors.

From **v0.1.18 beta**, the collector independently finds the newest complete **national production** timestamp and newest valid **national load** timestamp. Every international border pair also selects its own newest common export/import timestamp. ENTSO-E's 15-minute intervals can therefore differ between groups, especially during reporting disruption.

Each group has an **independent in-memory cache for less than 60 minutes** since its newest verified reporting timestamp. Re-fetching the same or older timestamp does not reset that age. Once a group has no newer validated data and its cache expires, dependent sensors become unavailable. No missing reading is treated as 0 MW. A source may be delayed even when `using_cached_data: false` – always compare `data_time_utc` with actual time.

Derived **production minus consumption** requires the same source quarter-hour for both groups. National import, export and net export require **all 11 border pairs for a common quarter-hour**. Combined sensors may show `last_successful_update_utc: null` because sources have independently verified times. For the balance sensor use its separate `production_time_utc`, `consumption_time_utc`, `production_using_cached_data` and `load_using_cached_data` attributes.

These are **reported ENTSO-E figures**, not an instant grid meter or a guaranteed complete picture of physical operation. XML may include fixed and variable-resolution series. Physical net export and reported production minus consumption are conceptually different quantities.

## ENTSO-E 14.1.B – reported annual installed generation capacity

A separate annual production-unit query (`documentType=A71`, `processType=A33`) obtains reported installed MW for SE1–SE4, grouped as nuclear, hydro, wind and other. The integration checks the four-zone data independently from the 15-minute feed, normally **every seven days**. A complete current-year snapshot is saved across Home Assistant restarts. It can be reused on transient errors, but **never after the reporting year changes**. The year transition is checked daily at 00:01 local time.

ENTSO-E 14.1.B generally covers larger production units (typically around **100 MW and above**); smaller units can sometimes appear, but coverage is **not complete**. Displayed reported installed capacity may therefore be less than the true installed national capacity. The four utilization sensors compute `reported generation MW / reported installed capacity MW × 100` and are **indicative** only. The percentage may exceed 100% because numerator and denominator have different reporting scope; this does not prove a physical impossibility. The current production measurement and annual installed capacity are also from different update schedules. See [sensor details](sensors.md) and [dashboard](installed-capacity-dashboard.md).

## Fingrid – Nordic frequency

Optional Fingrid Open Data dataset 177 is polled every 60 seconds with a separate API key. It is not a live second-by-second measurement; stale or failed readings become unavailable. Source time is distinct from fetch time.

## Nord Pool UMM – nuclear power and reserve

Nord Pool nuclear UMM reports are polled independently every **30 minutes** and contain reported capacity and outages, **not measured generation**. Six reactor references may be used for installed capacity. A missing qualifying UMM does not establish 100% availability. RSS windows and result limits can omit records; latest revisions and published end times may be changed. See [nuclear UMM details](nuclear.md).

Experimental Karlshamn G2 reserve monitoring uses a separate **five-minute** Nord Pool UMM collector. Its 330 MW contractual capacity is **not actual measured generation**. The current diagnostics cannot reliably classify physical reserve activation; an UMM message alone must not trigger an assumed active state. See [reserve dashboard](strategic-reserve-dashboard.md).

## Vattenfall and OKG – measured nuclear reactor generation

Six individual reactor power readings are read from public Vattenfall/OKG website information independently every five minutes. Readings older than 30 minutes or more than 3 minutes in the future are rejected. Published websites can change structure or deny automated requests, including HTTP 403. A genuine zero MW is kept as zero; incomplete plant/national totals are unavailable. See [reactor generation](reactor-generation.md).

## Operational safety

These information feeds can be incomplete, revised, delayed or unavailable. **Do not use them for protective relays, electrical safety functions, operational generation switching, reserve dispatch decisions or automated energy trading.**

## Future improvements

Better coverage/verification of smaller production units, richer per-group fetch diagnostics, more robust UMM revision/pagination handling and evaluation of documented operator APIs.
