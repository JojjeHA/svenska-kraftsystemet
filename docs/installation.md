# Installation and setup

## Requirements

- Home Assistant **2026.11.0** or later and internet access
- ENTSO-E Transparency Platform account and REST API token (**required**)
- Optional Fingrid Open Data API key for Nordic grid frequency
- Optional HACS installation
- Optional dashboard cards: [button-card](https://github.com/custom-cards/button-card) for the four dashboard examples. **Bar Card is not required** for these examples.

Nord Pool UMM **and** measured nuclear reactor production from Vattenfall/OKG require **no additional API key**.

## ENTSO-E API token

Register on the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/), verify the account, request REST API access according to its current instructions and generate a security token after approval. Keep this token secret; **never share it in issues, screenshots, messages or logs**.

## Install via HACS

1. In HACS, add `https://github.com/JojjeHA/svenska-kraftsystemet` as a custom repository of type **Integration**.
2. Download **Svenska kraftsystemet** and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**.
4. Select **Svenska kraftsystemet**, enter the ENTSO-E token and finish setup.
5. The integration creates the **Sveriges elsystem** device and ENTSO-E entities. Initial API collection runs in the background.

### Test v0.1.18 beta – installed capacity and ENTSO-E timestamp isolation

**Latest stable release remains v0.1.17.** To test the upcoming v0.1.18, select [v0.1.18-beta.2 (tag `v0.1.18b2`)](https://github.com/JojjeHA/svenska-kraftsystemet/releases/tag/v0.1.18b2) explicitly as a pre-release in HACS. Make a full Home Assistant backup, install the pre-release, and restart Home Assistant. The active development branch is `feature/installed-capacity`. The manifest will be advanced to `0.1.18b3` for the *next* pre-release after testing; do not assume that a b3 GitHub release already exists.

This beta adds five annual ENTSO-E **14.1.B** installed-capacity sensors and four calculated utilization percentages on **Sveriges elsystem**, using the existing ENTSO-E token. Capacity is fetched independently, normally every seven days, and complete current-year data can survive a Home Assistant restart. Previous-year data is never reused in the new year.

The quarterly collection keeps separate reporting timestamps and up-to-60-minute in-memory fallbacks for generation, national consumption and every border pair. The *production minus consumption* sensor is deliberately unavailable when production and consumption represent different quarter-hours. National physical-flow totals are unavailable if the required border-pair readings are not all available for one common quarter-hour.

Use [the new utilization dashboard](installed-capacity-dashboard.md) and [sensor details](sensors.md). Reported installed MW from 14.1.B covers **reported units only**, not necessarily all installed Swedish generation capacity.

### Upgrade to v0.1.16

Install the released **v0.1.16** through HACS and restart Home Assistant. Existing sensors retain their internal `unique_id` and registered entity IDs where Home Assistant preserves them.

The update adds measured-production readings for six reactors and four totals without replacing the 31 pre-existing UMM sensors. Initial source polling occurs in the background. If source access is denied, only the affected measured-production sensors and their dependent totals become unavailable.

Do **not** delete nuclear entities to correct their names. Older betas may retain longer entity IDs such as `sensor.forsmark_2_installerad_effekt_forsmark_2`; use entity settings to change them if desired, and update manual dashboard YAML references.

### Experimental strategic reserve – v0.1.17-beta.1

This pre-release adds a separate Karlshamn G2 UMM coordinator and three sensors: **Driftstatus**, **Kontrakterad effekt** and **Senaste G2-UMM**. Its independent Nord Pool UMM requests run every five minutes and do not replace nuclear monitoring. No additional key is required.

During the verified 2026–2027 contract period, **Driftstatus = Okänd** is intentional until actual reserve activation messages have been verified. Outside the contract period, the sensor reports **Utanför avtalsperiod**. Contracted 330 MW is *not* measured generation. This beta must not be used for operational decisions.

See [Strategic reserve dashboard](strategic-reserve-dashboard.md).

## Fingrid frequency – optional

1. Obtain a key from [Fingrid Open Data](https://data.fingrid.fi/).
2. Open **Settings → Devices & services → Svenska kraftsystemet → Configure**.
3. Enter the optional Fingrid API key.
4. The integration reloads and creates **Nordisk nätfrekvens**.

A blank password field when reopening the dialog retains a saved key; submitting an empty field does not clear it in the current options flow. Frequency is polled every 60 seconds from dataset 177. Failures do not stop ENTSO-E or nuclear updates.

## Nord Pool UMM and nuclear generation – automatic

Since v0.1.15, six reactor devices and a **Svensk kärnkraft** total device are automatically created with 31 Nord Pool UMM sensors. UMM polling is independent every **30 minutes**. Reported availability may be `unknown` even when installed capacity is known.

Since v0.1.16, each reactor device also gets **Aktuell produktion** (MW); four additional total-production sensors are registered on **Svensk kärnkraft**. These read Vattenfall and OKG every **5 minutes**, separately from UMM. A measured zero is distinct from missing data.

See [UMM details](nuclear.md), [measured production details](reactor-generation.md) and the [optional nuclear dashboard](nuclear-dashboard.md).

## Manual installation

Copy the directory `custom_components/svenska_kraftsystemet` into `/config/custom_components/svenska_kraftsystemet`, restart Home Assistant and configure the integration under **Settings → Devices & services**. Keep all modules together.

## Optional sensors

Some production-type and individual interconnector sensors are disabled by default. Under **Settings → Devices & services**, select the integration and **Sveriges elsystem**, show disabled entities, then enable the desired ones.
