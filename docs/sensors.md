# Sensors and calculations

## ENTSO-E – electricity production

Generation is reported by production type across Sweden's bidding zones SE1–SE4. The integration combines values for a selected common reported timestamp where possible.

| Enabled by default | Code | Disabled by default | Code |
|---|---|---|---|
| Natural gas | B04 | Biomass | B01 |
| Reservoir hydro | B12 | Lignite | B02 |
| Nuclear | B14 | Coal-derived gas | B03 |
| Solar | B16 | Hard coal | B05 |
| Onshore wind | B19 | Oil | B06 |
| Other | B20 | Oil shale | B07 |
| | | Peat | B08 |
| | | Geothermal | B09 |
| | | Pumped storage | B10 |
| | | Run-of-river hydro | B11 |
| | | Marine | B13 |
| | | Other renewable | B15 |
| | | Waste | B17 |
| | | Offshore wind | B18 |

Calculated groups: nuclear (`B14`), hydro (`B11+B12`), wind (`B18+B19`) and other reported production (remaining PSR categories). Each has an MW total and a percentage of **reported included production**, with separate sensors for **Summa rapporterad produktion** and **Rapporterad produktion minus förbrukning**. Missing production categories are not counted as measured zeros.

National derived totals require production data from all four Swedish zones and the presence, across Sweden as a whole, of nuclear, hydro, wind and `B20` other generation. This is intentionally conservative, not proof of independently complete national generation. See [data limitations](data-and-limitations.md).

## Consumption

Five consumption sensors in MW: SE1, SE2, SE3, SE4, and Sweden. The national value is retrieved from ENTSO-E independently rather than calculated as the sum of the four zone sensors.

## Physical international electricity flows

Enabled: **Export Sverige**, **Import Sverige**, **Nettoexport Sverige**, in MW. Net export is export minus import (negative means net import).

Disabled by default: individually configurable export, import and net export for **SE1–FI, SE1–NO4, SE2–NO3, SE2–NO4, SE3–NO1, SE3–FI, SE3–DK1, SE4–DK2, SE4–DE, SE4–PL, SE4–LT**. National flow totals are withheld if any configured border connection lacks values. Internal Swedish flows are excluded. Physical net export and reported generation minus consumption are different metrics.

## Fingrid – Nordic grid frequency (optional)

The **Nordisk nätfrekvens** sensor uses Fingrid Open Data **dataset 177**, Hz, polled independently every 60 seconds when a Fingrid API key is configured. It includes `measurement_start_utc`, `measurement_time_utc`, `published_at_utc`, `dataset_id: 177`, and `is_live: false`. No fresh reading within five minutes, or a failed update, makes it unavailable. Data is published, not a live second-by-second frequency stream.

Its default entity ID is usually `sensor.nordisk_natfrekvens`, depending on the Home Assistant entity registry.

## Nord Pool – Swedish nuclear reactor sensors

**Included in v0.1.15, without a Nord Pool API key.** The integration creates 31 sensors: installed capacity, available capacity, unavailable capacity, availability percentage and outage status for each of **Forsmark 1–3, Ringhals 3–4, Oskarshamn 3**, plus an installed-capacity total for all six reactors. Nord Pool is polled every 30 minutes through an independent coordinator.

Installed capacity comes from a validated UMM or, in its absence, published operator reference values. Reported available and unavailable MW and availability % are **unknown** without a qualifying active, current UMM event. Such missing values do **not** mean 0 MW or 100% capacity. They are not actual per-reactor generation.

See [complete unit list, reference capacities, entity examples, attributes and limitations](nuclear.md).
