# Dashboard – Strategisk reserv (Karlshamn G2)

Detta valfria Home Assistant-kort använder `custom:button-card` och matchar övriga frostade blå kort.

## Förutsättningar och installation

- Svenska kraftsystemet **v0.1.17 eller senare**.
- [custom:button-card](https://github.com/custom-cards/button-card) installerat som dashboard-resurs.
- Sensorernas entity-ID ska stämma med YAML-filen; kontrollera eventuella namnändringar.

| Entitet | Funktion |
|---|---|
| `sensor.strategisk_reserv_karlshamn_g2_driftstatus` | Konservativ driftstatus |
| `sensor.strategisk_reserv_karlshamn_g2_kontrakterad_effekt` | Kontrakterad kapacitet i MW |
| `sensor.strategisk_reserv_karlshamn_g2_senaste_g2_umm` | Senaste matchande UMM samt attribut |

Öppna ett **Manuellt kort** och klistra in den kompletta filen [strategic-reserve-dashboard.yaml](strategic-reserve-dashboard.yaml).

## Visning och klickfunktion

Driftstatus, kontrakterad effekt, avtalsperiod och UMM-uppgifter går att klicka på för Home Assistants **More info** (sensorhistorik och attribut). Nord Pool-länkar öppnar originalmeddelandet separat.

Kortet visar endast ett meddelande som aktuellt om det är yngre än sex **kalendermånader** och inte är avfärdat (`Dismissed`/`Canceled` etc.). Äldre träffar kan finnas kvar i sensorattribut men visas inte som aktuella. Kortet kontrollerar endast den senaste hittade träffens detaljer och kan därför inte garantera att inga andra meddelanden finns.

**Viktigt:** `330 MW` avser kontrakterad effekt, inte uppmätt produktion. Driftstatus `Okänd` under avtalsperioden är avsiktlig tills aktivering kan verifieras från en betrodd källa. UMM i sig är inte bevis på reservaktivering.
