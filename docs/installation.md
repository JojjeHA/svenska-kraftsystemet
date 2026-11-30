# Installation and setup

## Requirements

- Home Assistant **2026.11.0** or later and internet access
- ENTSO-E Transparency Platform account and REST API token (required)
- Optional Fingrid Open Data API key for Nordic grid frequency
- Optional HACS custom integration installation
- Optional dashboard cards: [Bar Card](https://github.com/vogon1/bar-card) and [button-card](https://github.com/custom-cards/button-card)

Nord Pool UMM nuclear monitoring does **not** require an additional API key.

## ENTSO-E API token

Register on the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/), verify the account, request REST API access according to its current instructions, and generate a security token after approval. Keep this token secret; **never share it in issues, screenshots, messages or logs**.

## Install via HACS

1. In HACS, add `https://github.com/JojjeHA/svenska-kraftsystemet` as a custom repository of type **Integration**.
2. Download **Svenska kraftsystemet** and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**.
4. Select **Svenska kraftsystemet**, enter the ENTSO-E token and finish setup.
5. The integration creates the **Sveriges elsystem** device and its ENTSO-E entities. Initial API collection runs in the background, so values may be temporarily unavailable.

### Upgrading from a previous beta

Install the latest released version using HACS and restart Home Assistant. Existing entities retain their `unique_id`, registered entity IDs and history where Home Assistant can preserve them. Do **not** delete nuclear reactor entities merely to correct their names. Earlier betas sometimes generated repeated names such as `sensor.forsmark_2_installerad_effekt_forsmark_2`; after the corrected names are installed, use Home Assistant's entity settings to restore or manually edit the entity ID if desired, and update any manually written YAML references.

## Fingrid frequency – optional

1. Get a key from [Fingrid Open Data](https://data.fingrid.fi/) using Fingrid's current instructions.
2. Open **Settings → Devices & services → Svenska kraftsystemet → Configure**.
3. Enter the optional Fingrid API key.
4. The integration reloads and creates **Nordisk nätfrekvens**; find it under its device or **Developer tools → States**.

A blank password field on returning to the dialog retains the previously stored key. In the current options flow, submitting an empty field does not clear a saved Fingrid key. Frequency is polled every 60 seconds from dataset 177; stale readings (older than five minutes) or failed updates cause the frequency sensor to become unavailable. Fingrid failures do not stop ENTSO-E or Nord Pool collection.

## Nord Pool nuclear monitoring – included automatically

With v0.1.15, **six nuclear devices** and a **Svensk kärnkraft** total device are added automatically, with 31 sensors altogether. There is no Nord Pool setup dialog, key, or helper to create. The client refreshes the UMM feed every 30 minutes, separately from ENTSO-E and Fingrid. Sensors can initially show `unknown` while the first fetch completes. Installed-capacity reference values are available even where no qualifying active UMM exists.

See [nuclear sensor details](nuclear.md) and the [optional compact nuclear dashboard](nuclear-dashboard.md).

## Manual installation

Copy the directory `custom_components/svenska_kraftsystemet` into `/config/custom_components/svenska_kraftsystemet`, restart Home Assistant, and configure the integration under **Settings → Devices & services**. Keep the whole directory and all its modules together.

## Optional sensors

Some production-type and individual interconnector sensors are disabled by default. Under **Settings → Devices & services**, select the integration and **Sveriges elsystem**, show disabled entities, then enable the ones needed. Existing preferences normally remain unchanged after an upgrade.
