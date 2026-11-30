# Installation and setup

Installation through HACS or manually, plus configuration and optional sensors.

## Requirements

- Home Assistant 2026.11.0 or newer
- Internet connection
- ENTSO-E Transparency Platform account and REST API security token
- HACS Marketplace for installing through a custom repository
- Optional: Fingrid Open Data API key for Nordic frequency (v0.1.12 pre-release)
- Optional: Bar Card for the production dashboard and `button-card` for the frequency gauge

## Obtaining an ENTSO-E API token

1. Register at [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/).
2. Verify your email address.
3. Request REST API access according to ENTSO-E's current instructions.
4. After approval, generate a security token in your account settings.
5. Store the token securely.

**Never publish your API token in GitHub, Home Assistant screenshots, logs, or issue reports.**

## Installation

### HACS Marketplace – Custom repository

1. Open **HACS Marketplace**.
2. Open the menu and select **Custom repositories**.
3. Enter `https://github.com/JojjeHA/svenska-kraftsystemet` and select **Integration**.
4. Add the repository, find **Svenska kraftsystemet**, and download it.
5. Restart Home Assistant.

### Configure the integration

1. Open **Settings → Devices & services → Add integration**.
2. Search for **Svenska kraftsystemet**.
3. Enter your ENTSO-E API token.
4. Complete the configuration.

The integration creates a device named **Sveriges elsystem**. Sensors are registered immediately; the initial API collection runs in the background, so values can temporarily appear as `Unavailable` after startup.

### Optional: Nordic grid frequency (Fingrid)

Nordic grid frequency is available for testing in **v0.1.12 (pre-release)**. This feature does not replace the required ENTSO-E token.

1. Obtain an API key from [Fingrid Open Data](https://data.fingrid.fi/) following Fingrid's current access instructions.
2. Install the **v0.1.12 pre-release** via HACS and restart Home Assistant so the Python code is loaded.
3. Open **Settings → Devices & services → Svenska kraftsystemet → Configure**.
4. Enter the separate **Fingrid API key (optional)** and submit.
5. The integration reloads automatically. Find **Nordisk nätfrekvens** under its Fingrid device or **Developer tools → States**.

The key is stored in Home Assistant's integration options; never share it. The password field is blank when revisiting the dialog: **leaving it blank retains the previously stored key**. In this release, that dialog does not support clearing a stored Fingrid key by submitting an empty field.

The frequency sensor uses an independent coordinator that polls Fingrid's **dataset 177** every **60 seconds**. Measurements may be published less frequently than the polls. If the request fails or the measurement is more than **five minutes** old, the sensor becomes unavailable. Without a Fingrid key, the normal ENTSO-E sensors still work.

See [the SVK-inspired frequency dashboard card](dashboard.md) for an optional needle gauge. It requires `custom:button-card` installed separately.

### Manual installation

Copy `custom_components/svenska_kraftsystemet` into `/config/custom_components/svenska_kraftsystemet`, restart Home Assistant, and configure the integration through **Settings → Devices & services**.

## Managing optional sensors

To enable a disabled entity in Home Assistant:

1. Open **Settings → Devices & services**.
2. Select **Svenska kraftsystemet**, then the device **Sveriges elsystem**.
3. Open the entity list and include disabled entities.
4. Select an optional entity and enable it.

Default enabled/disabled settings apply to newly registered entities. Updating an existing installation preserves previous entity-registry preferences.
