# Dashboard – Strategisk reserv (Karlshamn G2)

Detta valfria Home Assistant-kort använder `custom:button-card` och matchar utseendet på `docs/nuclear-dashboard.yaml`.

## Förutsättningar

- Svenska kraftsystemet **v0.1.17-beta.1** eller senare med sensorerna för Karlshamn G2.
- `custom:button-card` installerat som dashboard-resurs.
- Sensorernas entity-ID enligt nedan; ändra YAML-filen om du har bytt namn i Home Assistant.

| Entitet | Funktion |
| --- | --- |
| `sensor.strategisk_reserv_karlshamn_g2_driftstatus` | Konservativ driftstatus |
| `sensor.strategisk_reserv_karlshamn_g2_kontrakterad_effekt` | Kontrakterad kapacitet i MW |
| `sensor.strategisk_reserv_karlshamn_g2_senaste_g2_umm` | Senaste matchande UMM samt attribut |

## Användning

Öppna din dashboard i redigeringsläge, lägg till **Manuellt kort** och klistra in hela innehållet i [`strategic-reserve-dashboard.yaml`](strategic-reserve-dashboard.yaml).

Kortet visar avtalsstatus och kontrakterad kapacitet. Senaste meddelandet i sensorattributen visas som **aktuellt** endast om det är yngre än sex kalendermånader och inte har status `Dismissed`/`Canceled` (eller motsvarande avfärdad status). I annat fall visar kortet **Inga aktuella meddelanden**. Äldre meddelanden förblir tillgängliga via Home Assistant-sensorn.

**Begränsning:** Denna version granskar endast *senast hittade* meddelandets detaljer, inte samtliga historiska meddelanden. Frånvaro av ett synligt meddelande betyder därför inte att alla UMM har genomsökts eller att reserven är inaktiv.

**Viktigt:** `330 MW` avser kontrakterad effekt, inte uppmätt elproduktion. Betans `Okänd` är avsiktligt; meddelanden klassificeras ännu inte automatiskt som aktivering, höjd beredskap eller minimidrift. Kortet är inte avsett för säkerhetskritiska driftbeslut.
