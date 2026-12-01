# Swedish nuclear reactors – Nord Pool UMM

Introduced in **v0.1.15**. Six reactors, **31 capacity/outage sensors**, 30-minute independent polling, no additional Nord Pool API key.

**New in v0.1.16:** Six **Aktuell produktion** sensors and four measured-production totals are separate from the UMM sensors, supplied by Vattenfall and OKG. See [actual reactor generation](reactor-generation.md). The UMM interpretation documented below is unchanged.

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

Sources: [Forsmark](https://karnkraft.vattenfall.se/forsmark/produktion/), [Ringhals](https://karnkraft.vattenfall.se/ringhals/), [OKG](https://okg.se/). These are reference capacities rather than instantaneous availability; newer validated UMM values can replace them.

## UMM sensors

Each reactor device has five UMM sensors:

| Sensor name | Unit | Meaning |
|---|---|---|
| Installerad effekt | MW | Last validated UMM installed capacity; otherwise published reference |
| Tillgänglig effekt | MW | Available capacity in a qualifying current UMM |
| Otillgänglig effekt | MW | Unavailable capacity in that same current UMM |
| Tillgänglighet | % | 100 × reported available / installed, only with both values |
| Driftstatus | text | `Planerat avbrott`, `Oplanerat avbrott`, `Okänd` or `Ofullständigt underlag` |

The **Svensk kärnkraft** device provides UMM **Installerad effekt totalt** (MW). It is not a production reading.

Example UMM entity IDs:

- `sensor.forsmark_2_installerad_effekt`
- `sensor.forsmark_2_tillganglig_effekt`
- `sensor.forsmark_2_otillganglig_effekt`
- `sensor.forsmark_2_tillganglighet`
- `sensor.forsmark_2_driftstatus`
- `sensor.svensk_karnkraft_installerad_effekt_totalt`

Existing installations may retain longer IDs such as `sensor.forsmark_2_installerad_effekt_forsmark_2`. Internal `unique_id` values have not been changed.

## Measured generation versus UMM

The separate **Aktuell produktion** (MW) sensor on each reactor reflects the plant operator's reported power output. It may show **0 MW** even when the UMM available capacity is unknown. The four measured-production totals are not replacements for the UMM installed-capacity total; see [sensor details](reactor-generation.md).

## UMM attributes

UMM reactor sensors expose `source`, `measured_generation: false`, `note`, `event_start`, `event_end`, `reason`, `remarks`, `message_url`, `message_revision`, `published_utc`, `installed_source_message_id`, `installed_capacity_source`, `feed_truncated`, `last_fetch_utc` where supported. These timestamps and status messages describe UMM reports, **not** the time of a power measurement.

Reference-only installed capacities have no `installed_source_message_id`. The message link refers to the original Nord Pool report.

## How UMM is interpreted

The integration requests UMM records for Swedish bidding zones SE1–SE4, filters for production-unavailability reports with nuclear fuel type and matches six units by verified EIC identifiers where available, otherwise by normalized names.

A moving event-search window and RSS response limit of **500** items apply. When the limit is reached the feed is flagged as potentially truncated. Even fewer than 500 items does not guarantee exhaustive data.

Only the highest revision for a particular message ID in the current RSS snapshot is considered. For outage values, the message must be `Active` and its event interval must cover the present time; an Active publication alone does not establish a currently ongoing outage. `Dismissed` messages do not count as active outages.

Installed capacity is read from `Installed Capacity`, or inferred from available plus unavailable capacity in the same qualified UMM production-unit row. Contradictory values are rejected. Validated UMM capacity is persisted across Home Assistant restarts; initial reference values are not persisted as evidence of a UMM.

## Important limitations

- **UMM reports are capacity/outage disclosures, not measurements of reactor electricity production.**
- No qualifying UMM means **unknown availability**, not assumed 100%.
- `unknown` denotes no qualifying reported value; `unavailable` may indicate failed collection.
- UMM feed completeness is not guaranteed, even if `feed_truncated: false`.
- Overlapping messages are not aggregated mathematically; the latest eligible publication is selected.
- The moving search window is neither a complete future outage calendar nor a historical archive.
- Cancelled/revised messages and rows within a message can require interpretation.
- Published outage end dates are estimates; ramp-up to normal power may take additional time.
- UMM timestamps are interpreted in Swedish local market time; daylight-saving transitions can be ambiguous.
- Installed-capacity reference values can become outdated.
- Do not use UMM or measured-production values to automate safety-critical switching.

## Dashboard

The [optional blue nuclear dashboard](nuclear-dashboard.md) shows measured reactor MW, installed power, source timestamps and Nord Pool UMM outage messages. It requires `custom:button-card` but no new Home Assistant helpers.
