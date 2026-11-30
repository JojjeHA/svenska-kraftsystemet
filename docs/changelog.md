# Version history

Release history for Svenska kraftsystemet. The v0.1.15 stable release should be published **only after validating the final installed package**.

### v0.1.15 – Planned stable release: nuclear availability and Nordic frequency

- Introduce Nord Pool Urgent Market Message (UMM) retrieval for Swedish nuclear reactors with an independent 30-minute coordinator; no separate Nord Pool API key.
- Add five sensors per reactor (installed/available/unavailable MW, availability %, planned/unplanned outage status) for Forsmark 1–3, Ringhals 3–4 and Oskarshamn 3, plus one national installed-capacity total: 31 new sensors.
- Add operator-published installed-capacity reference values for six reactors; use validated Nord Pool values in preference, and persist sourced installed capacity across restarts.
- Include outage period, reason, remarks, revision, report source and clickable Nord Pool message URL as sensor attributes.
- Distinguish missing capacity (`unknown`) from failed coordinator updates (`unavailable`); do not infer full availability in the absence of a UMM.
- Correct nuclear entity naming without changing existing unique IDs; existing entity IDs may need optional manual restoration.
- Include the Fingrid Nordic-frequency functionality from the v0.1.12 development series and earlier ENTSO-E reliability work.
- Update installation, sensor, data-quality and dashboard documentation; add a complete compact blue nuclear `button-card` example.
- **Not included:** actual measured generation per individual reactor, verified full national installed power capacity by production type, or complete UMM historical coverage.

### v0.1.15-beta.1 through beta.4 – Development testing

- Initial Nord Pool nuclear coordinator, sensor devices and 31 entities.
- Add installed-capacity reference fallback values and capacity source information.
- Fix repeated reactor names; distinguish unknown values from unavailable data.

### v0.1.14 – Previous stable release

- Prior stable ENTSO-E and Fingrid-related improvements, preceding the Nord Pool nuclear work.

### v0.1.12 – Pre-release (Nordic grid frequency)

- Add optional Fingrid Open Data API-key configuration using Home Assistant's Configure / Options Flow.
- Add frequency retrieval from Fingrid dataset 177, with independent 60-second polling coordinator.
- Add Nordisk nätfrekvens (Hz), measurement and publication timestamps, and stale-data checks.
- Preserve ENTSO-E unique IDs; include optional `custom:button-card` SVG frequency dashboard.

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
