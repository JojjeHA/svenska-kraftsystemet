# Sensors and calculations

## ENTSO-E – reported electricity production

Production by type in Swedish zones SE1–SE4 uses the ENTSO-E A75 feed. Calculated national groups are **Kärnkraft (B14)**, **Vattenkraft (B11 + B12)**, **Vindkraft (B18 + B19)** and **Övrig produktion** (remaining reported categories), with production totals and shares. The national total requires complete four-zone data and principal groups; unreported categories are never assumed zero. Other production types can be individually enabled in Home Assistant.

The normal selection starts about 45 minutes behind the present quarter-hour, searching backward within a six-hour window. The corresponding source time is available as `data_time_utc`; do not confuse this with the fetch time.

## Consumption

Five MW sensors: SE1, SE2, SE3, SE4 and **Elförbrukning Sverige**. National consumption is read independently from ENTSO-E rather than summed from zone readings.

## International physical flows

National **Export Sverige**, **Import Sverige** and **Nettoexport Sverige** are enabled. Eleven international border pairs (SE1–FI, SE1–NO4, SE2–NO3, SE2–NO4, SE3–NO1, SE3–FI, SE3–DK1, SE4–DK2, SE4–DE, SE4–PL, SE4–LT) have individually configurable export, import and net sensors. Internal Swedish flows are excluded. Net export = export − import; a negative result indicates net import.

**v0.1.18 beta:** Production, national load and **each border pair** are selected and cached independently. A locally cached group expires after 60 minutes without a new validated reporting timestamp. National export/import/net need all 11 border pairs from the *same* quarter-hour. **Rapporterad produktion minus förbrukning** becomes unavailable when national production and consumption have different source timestamps, and exposes both `production_time_utc` and `consumption_time_utc`. Missing source data is not zero. See [data limitations](data-and-limitations.md).

## Nine new sensors – reported annual installed capacity (v0.1.18 beta)

Five sensors on **Sveriges elsystem**, units MW:

| Sensor | Example entity ID |
|---|---|
| Rapporterad installerad effekt Kärnkraft | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_karnkraft` |
| Rapporterad installerad effekt Vattenkraft | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_vattenkraft` |
| Rapporterad installerad effekt Vindkraft | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_vindkraft` |
| Rapporterad installerad effekt Övrig produktion | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_ovrig_produktion` |
| Rapporterad installerad effekt Sverige totalt | `sensor.sveriges_elsystem_rapporterad_installerad_effekt_sverige_totalt` |

Four **Nyttjandegrad av installerad effekt** sensors (%): Kärnkraft, Vattenkraft, Vindkraft and Övrig produktion, for example `sensor.sveriges_elsystem_nyttjandegrad_av_installerad_effekt_karnkraft`.

Utilization = `reported generation MW / reported installed MW × 100`. These values are **indicative** because 14.1.B primarily reports larger units (around 100 MW and above) and is not guaranteed to include all Swedish production units. Utilization can exceed 100% if the denominator omits smaller units. Missing numerator/denominator results in unavailable, never assumed zero.

Capacity attributes: `reporting_year`, `reported_unit_count`, `capacity_scope: reported_units_only`, `complete_national_capacity: false`, `using_cached_data`, `cache_age_hours`, `last_successful_update_utc` and disclaimer. Utilization attributes include `production_time_utc`, `current_production_mw`, `reported_installed_capacity_mw`, `capacity_reporting_year` and `indicative: true`. Capacity normally updates weekly, with a persistent same-year backup, **not** the hourly short-lived production cache.

See the [installed-capacity dashboard](installed-capacity-dashboard.md).

## Fingrid – Nordic frequency (optional)

**Nordisk nätfrekvens** from Fingrid dataset 177 uses independent 60-second polling and an optional Fingrid API key. Its source timestamp is separate from Home Assistant's update time. An old reading is rejected; it is not a safety instrument.

## Nord Pool UMM – Swedish nuclear availability

Six reactors (Forsmark 1–3, Ringhals 3–4, Oskarshamn 3): five sensors per reactor plus a total installed-capacity sensor, **31 sensors** in all. Values describe installed/available/unavailable MW, reported availability (%) and outage status. Missing current UMM means unknown available capacity, not full availability. See [nuclear details](nuclear.md).

## Measured reactor production – Vattenfall / OKG

Six measured generation sensors (`sensor.forsmark_1_aktuell_produktion`, etc.) plus four plant/Sweden totals, read independently every five minutes. Missing constituent readings withhold dependent totals; a valid 0 MW remains 0 MW. See [measured generation](reactor-generation.md) and the [nuclear dashboard](nuclear-dashboard.md).

## Karlshamn G2 strategic reserve

Three diagnostic sensors: Driftstatus, Kontrakterad effekt, Senaste G2-UMM. Current contract status may be `Okänd`; UMM reports are not proof of actual activation. See [reserve dashboard](strategic-reserve-dashboard.md).
