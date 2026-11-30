# Swedish nuclear reactors – Nord Pool UMM

Introduced in **v0.1.15**. Six reactors, 31 sensors, 30-minute independent polling, no extra Nord Pool API key.

## Units and installed-capacity reference values

| Reactor | Reference capacity (MW) | Primary reference |
|---|---:|---|
| Forsmark 1 | 1,103 | Vattenfall |
| Forsmark 2 | 1,121 | Vattenfall |
| Forsmark 3 | 1,172 | Vattenfall |
| Ringhals 3 | 1,081 | Vattenfall |
| Ringhals 4 | 1,134 | Vattenfall |
| Oskarshamn 3 | 1,450 | OKG |
| **Total** | **7,061** | Sum of reference capacities |

Sources: [Forsmark production](https://karnkraft.vattenfall.se/forsmark/produktion/), [Ringhals production](https://karnkraft.vattenfall.se/ringhals/produktion), [OKG](https://okg.se/). These are **reference capacities**, not guaranteed instantaneous availability; published capacities and units may change over time. The integration may replace a reference value with a validated, newer Nord Pool report.

## Sensors

Each reactor device has five sensors:

| Sensor name under device | Unit | Meaning |
|---|---|---|
| Installed capacity (`Installerad effekt`) | MW | Last validated UMM installed MW, otherwise published reference value |
| Available capacity (`Tillgänglig effekt`) | MW | Availability stated in a qualifying UMM whose event interval covers now |
| Unavailable capacity (`Otillgänglig effekt`) | MW | Capacity stated as unavailable in that same qualifying UMM |
| Availability (`Tillgänglighet`) | % | 100 × reported available MW / installed MW, only when both values exist |
| Outage status (`Driftstatus`) | text | `Planerat avbrott`, `Oplanerat avbrott`, `Okänd` or `Ofullständigt underlag` |

The separate **Svensk kärnkraft** device provides **Installerad effekt totalt** (MW), the sum of the six installed-capacity sensors where all six have a reference or validated value. The total does **not** measure production or total available output.

Entity IDs are assigned by Home Assistant and may differ after upgrades or user customizations. Examples after restoring an entity ID from corrected naming:

- `sensor.forsmark_2_installerad_effekt`
- `sensor.forsmark_2_tillganglig_effekt`
- `sensor.forsmark_2_otillganglig_effekt`
- `sensor.forsmark_2_tillganglighet`
- `sensor.forsmark_2_driftstatus`
- `sensor.svensk_karnkraft_installerad_effekt_totalt`

Older installations may retain longer IDs such as `sensor.forsmark_2_installerad_effekt_forsmark_2`. No need to delete and recreate entities: names and entity IDs can be adjusted in Home Assistant's entity registry. Internal `unique_id` values remain unchanged.

## Attributes

Reactor sensors carry `source`, `measured_generation` (`false`), `note`, `event_start`, `event_end`, `reason`, `remarks`, `message_url`, `message_revision`, `published_utc`, `installed_source_message_id`, `installed_capacity_source`, `feed_truncated`, and `last_fetch_utc` when supported by the latest snapshot. Event timestamps are emitted as UTC-offset ISO timestamps; the optional dashboard converts them into local time.

`installed_capacity_source` distinguishes a saved or current Nord Pool UMM capacity from a published utility reference value. An empty `installed_source_message_id` is normal for reference-only values. `last_fetch_utc` is the retrieval time, not the publication time of the outage.

## How UMM data is interpreted

The integration requests UMM records for Swedish bidding zones SE1–SE4, without filtering market participants. It parses **production unavailability** reports with fuel type `Nuclear` and identifies six known reactors by verified EIC identifiers where available and otherwise normalized reactor names. A moving search window covers events near the current date. The RSS item limit is 500; when the limit is reached the snapshot is flagged as potentially truncated.

Only the highest **revision for a given message ID** is considered within the returned RSS snapshot. Outage values require `Active` message status and a current event interval (`start ≤ now < end`). An `Active` message means the publication is active, not that its event necessarily takes place at this moment. Reports with status `Dismissed` do not count as active outages.

Installed capacity is taken directly from `Installed Capacity`, or inferred from *available + unavailable* when both values are present in the same UMM production-unit row. Contradictory values are rejected. Validated published capacity values are persisted across Home Assistant restarts; missing reports do not erase them. Initial reference values are not persisted as evidence of a UMM publication.

## Important limitations

- **UMM reports are availability disclosures, not actual measured reactor generation.** The integration does not provide individual reactor power output.
- Lack of an active UMM report means **unknown current availability**, never assumed 100%. A reactor with known installed MW may still show `unknown` availability and `Okänd` status.
- `unknown` means no current reported value; `unavailable` may indicate coordinator or API failure. During a failed refresh, entities may be unavailable even when installed reference values are known.
- RSS completeness is **not guaranteed** by `feed_truncated: false`: limits, service-side selection, omitted older events, missed corrections and source outages remain possible.
- The moving event-search window does **not** constitute a complete future outage calendar or comprehensive historical archive.
- A reactor can have several overlapping messages; current code chooses the newest eligible published message rather than combining capacities, so complex overlaps need more validation.
- Cancelled or revised messages and multiple rows within a single UMM require caution; do not use availability to automate electrical loads or make safety decisions.
- Dates in UMM HTML are interpreted as Swedish local market time. Ambiguous times during daylight-saving changes may require future refinement.
- Installed-capacity reference values may become outdated. Verify against operator publications when accuracy matters.

## Dashboard

The optional [compact blue nuclear dashboard card](nuclear-dashboard.md) shows six units, capacity bars, clearly marked planned/unplanned events, projected outage end dates and clickable Nord Pool message links. It uses `custom:button-card` and is **not required** for the integration's sensors.
