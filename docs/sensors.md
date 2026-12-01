# Sensors and calculations

## ENTSO-E – electricity production

Generation is reported by production type across Swedish bidding zones SE1–SE4, combined for a selected common reported timestamp where possible.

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

Calculated groups: nuclear (`B14`), hydro (`B11+B12`), wind (`B18+B19`) and other reported production (remaining PSR categories). Each has an MW total and a percentage of **reported included production**, with separate **Summa rapporterad produktion** and **Rapporterad produktion minus förbrukning** sensors.

National derived totals require data from all four Swedish zones and presence, across Sweden, of nuclear, hydro, wind and `B20` other generation. Missing categories are not assumed to be measured zero; see [limitations](data-and-limitations.md).

## Consumption

Five MW sensors: SE1, SE2, SE3, SE4 and Sweden. The national reading is obtained independently from ENTSO-E rather than calculated from the four zone sensors.

## Physical international electricity flows

Enabled: **Export Sverige**, **Import Sverige**, **Nettoexport Sverige** in MW. Net export is export minus import; a negative value indicates net import.

Disabled by default: configurable individual export, import and net export for **SE1–FI, SE1–NO4, SE2–NO3, SE2–NO4, SE3–NO1, SE3–FI, SE3–DK1, SE4–DK2, SE4–DE, SE4–PL, SE4–LT**. National totals are withheld if a border reading is missing. Internal Swedish flows are excluded. Physical net export differs from reported generation minus consumption.

## Fingrid – Nordic grid frequency (optional)

**Nordisk nätfrekvens** uses Fingrid Open Data **dataset 177**, in Hz, polled independently every 60 seconds with an optional API key. Attributes include `measurement_start_utc`, `measurement_time_utc`, `published_at_utc`, `dataset_id: 177`, and `is_live: false`. Failed or older-than-five-minute readings become unavailable.

The default entity ID is usually `sensor.nordisk_natfrekvens`, depending on the entity registry.

## Nord Pool UMM – Swedish nuclear reactor availability

Included since **v0.1.15**, without a Nord Pool API key: 31 sensors total — installed capacity, available capacity, unavailable capacity, availability percentage and outage status for each of **Forsmark 1–3, Ringhals 3–4 and Oskarshamn 3**, plus an installed-capacity total.

UMM is polled every 30 minutes. Installed MW comes from a validated UMM or an operator reference. Available/unavailable MW and availability percentage remain unknown without a qualifying current active UMM. Missing UMM values are **not 0 MW or 100%** and do not represent measured output.

See [nuclear UMM details](nuclear.md).

## Measured Swedish nuclear production – Vattenfall and OKG

Added in **v0.1.16**, with no additional API key. Ten additional MW sensors, polled independently every **five minutes**:

| Reactor | Sensor name | Example entity ID |
|---|---|---|
| Forsmark 1 | Aktuell produktion | `sensor.forsmark_1_aktuell_produktion` |
| Forsmark 2 | Aktuell produktion | `sensor.forsmark_2_aktuell_produktion` |
| Forsmark 3 | Aktuell produktion | `sensor.forsmark_3_aktuell_produktion` |
| Ringhals 3 | Aktuell produktion | `sensor.ringhals_3_aktuell_produktion` |
| Ringhals 4 | Aktuell produktion | `sensor.ringhals_4_aktuell_produktion` |
| Oskarshamn 3 | Aktuell produktion | `sensor.oskarshamn_3_aktuell_produktion` |

Four more MW sensors under **Svensk kärnkraft**: **Forsmark aktuell produktion totalt**, **Ringhals aktuell produktion totalt**, **Oskarshamn aktuell produktion totalt**, and **Svensk kärnkraft aktuell produktion totalt**. Their entity IDs depend on the Home Assistant registry.

Totals require **every included reactor reading** to be current. Measured **0 MW is a valid reading**; failed or missing measurements show as unavailable instead of being interpreted as zero.

Attributes include source, original source URL and UTC measurement timestamp. Measurements older than 30 minutes are discarded. See [measured generation: sources, attributes and limitations](reactor-generation.md) and the [blue dashboard example](nuclear-dashboard.md).

**Note:** ENTSO-E `B14` is *reported aggregated nuclear generation* for a potentially different timestamp. It is not necessarily numerically equal to the sum of the six individual power measurements.
