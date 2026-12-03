# Version history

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
