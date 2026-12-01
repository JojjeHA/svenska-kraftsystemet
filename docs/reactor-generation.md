# Actual Swedish nuclear reactor generation

Introduced in **v0.1.16**, this integration adds **10 measured-generation sensors**: six individual reactors and four totals. This feed is independent of both ENTSO-E generation-by-fuel reports and Nord Pool's UMM capacity/outage feed.

## Sources and cadence

| Plant | Units | Source | Update interval |
|---|---|---|---|
| Forsmark | 1, 2, 3 | [Vattenfall production](https://karnkraft.vattenfall.se/forsmark/produktion/) | 5-minute polling |
| Ringhals | 3, 4 | [Vattenfall](https://karnkraft.vattenfall.se/ringhals/) | 5-minute polling |
| Oskarshamn | 3 | [OKG](https://okg.se/) | 5-minute polling |

The Vattenfall pages publish an embedded JSON object. The OKG website publishes a JSON endpoint. These are publicly accessible website feeds, **not contractual or documented stable APIs**, and site changes or automated-access restrictions may cause temporary loss of data. Vattenfall requests use browser-compatible HTTP request headers as of the beta.2 correction. No additional API key is needed.

## Sensors

Each reactor device gains **Aktuell produktion** (MW), alongside the five existing Nord Pool UMM sensors. Examples of default Home Assistant entity IDs (your registry may differ):

| Unit | Example entity ID |
|---|---|
| Forsmark 1 | `sensor.forsmark_1_aktuell_produktion` |
| Forsmark 2 | `sensor.forsmark_2_aktuell_produktion` |
| Forsmark 3 | `sensor.forsmark_3_aktuell_produktion` |
| Ringhals 3 | `sensor.ringhals_3_aktuell_produktion` |
| Ringhals 4 | `sensor.ringhals_4_aktuell_produktion` |
| Oskarshamn 3 | `sensor.oskarshamn_3_aktuell_produktion` |

The **Svensk kärnkraft** device also receives four aggregate MW sensors:

- `Forsmark aktuell produktion totalt` (all three units)
- `Ringhals aktuell produktion totalt` (both units)
- `Oskarshamn aktuell produktion totalt` (Oskarshamn 3)
- `Svensk kärnkraft aktuell produktion totalt` (all six units)

These totals require **every included reactor** to have a valid current reading. Incomplete totals are unavailable rather than treating missing data as zero. Real measured **0 MW remains 0 MW**.

## Attributes and freshness

Individual measured-generation sensors expose `source`, `source_url`, `measured_generation: true`, `measurement_time_utc`, and, where supplied, `published_at_utc` and `percent_of_source_reference`. Timestamps are UTC ISO 8601 values. The measurement time is distinct from the time the integration fetches the page.

A measurement is rejected if older than **30 minutes** or more than **3 minutes in the future**. For OKG, the integration also validates publication time and consistency with measurement time. Fetches are independent across plants: failure to fetch Vattenfall does not prevent Oskarshamn updates. If one plant fails, its units and dependent totals become unavailable; the other plant values may continue updating.

## Distinguishing the measurements

- **Aktuell produktion (MW)** is measured reactor output from Vattenfall or OKG.
- **Installerad effekt (MW)** is the published/UMM-validated capacity reference.
- **Tillgänglig effekt (MW)** and **Driftstatus** are disclosures from Nord Pool UMM and may be unknown when there is no qualifying report.
- **ENTSO-E Rapporterad produktion Kärnkraft** is aggregated reported Swedish nuclear generation per selected reporting timestamp, and can differ from the sum of per-reactor measurements because of timing and reporting scope.

Do not infer reactor operation solely from a Nord Pool availability value. Do not use these public readings for safety-critical control, electrical load switching, or operational decisions.

For an optional six-reactor dashboard, see [nuclear-dashboard.md](nuclear-dashboard.md).
