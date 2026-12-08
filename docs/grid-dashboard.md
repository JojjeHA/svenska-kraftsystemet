
# Dashboard – Sveriges elsystem

Detta valfria Home Assistant-kort använder samma frostade blå design som de övriga exemplen och kräver [custom:button-card](https://github.com/custom-cards/button-card).

## Användning

Öppna din dashboard i redigeringsläge, lägg till **Manuellt kort** och klistra in den kompletta filen [grid-dashboard.yaml](grid-dashboard.yaml).

Anpassa entity-ID om de har döpts om i Home Assistant. Ingen Python-ändring krävs.

Kortet visar rapporterad produktion per kraftslag (MW och andel), elförbrukning, produktion minus förbrukning, import, export, nettoexport och nordisk nätfrekvens.

## More info

Produktionsvärden, procentandelar, staplar, elbalans, fysiska flöden och frekvensmätaren är klickbara och öppnar motsvarande sensor med historik och attribut.

Historiken beror på Home Assistants Recorder-inställningar.

## Tolkning av mätvärden

ENTSO-E:s data kan fördröjas eller saknas.

Sedan v0.1.18 krävs att produktion och förbrukning har samma rapporterade kvart för att visa differensen.

Vid olika tidsstämplar blir differensen unavailable/`—` i stället för en missvisande siffra.

Saknade mätvärden ersätts aldrig med 0.

Denna differens är inte en prognos för effektbrist.

## Förbättrad tillgänglighet i v0.1.19

Från v0.1.19 använder Sveriges totala import, export och nettoexport ett separat synkroniserat mätunderlag.

Samtliga internationella gränsförbindelser måste ha giltiga mätvärden från samma rapporteringsintervall.

Enskilda gränsförbindelser kan därför visa nyare mätvärden än de nationella totalsummorna.

Vid tillfälliga störningar hos dataleverantörerna kan senast verifierade mätvärden behållas inom följande gränser:

| Datakälla | Begränsning |
|---|---|
| ENTSO-E | Mindre än 60 minuter sedan senaste lyckade verifiering |
| ENTSO-E | Mätvärdet får vara högst sex timmar gammalt |
| Statnett | Mätvärdet får vara högst fem minuter gammalt |

När giltigt underlag saknas och tillämpliga åldersgränser har passerats blir berörda sensorer otillgängliga.

## Kontrollera mätvärdets aktualitet

Klicka på ett värde i kortet för att öppna motsvarande sensor.

Berörda ENTSO-E- och Statnett-sensorer har följande diagnostiska attribut:

| Attribut | Betydelse |
|---|---|
| `data_time_utc` | Mätvärdets ursprungliga tidsstämpel |
| `data_age_minutes` | Mätvärdets ålder i minuter |
| `using_cached_data` | Om ett tidigare verifierat mätvärde används som reserv |
| `cache_age_minutes` | Tid sedan senaste lyckade verifiering vid användning av reservvärde |
| `last_successful_update_utc` | Tidpunkt för senaste lyckade verifiering |

Ett cachat mätvärde behåller alltid sin ursprungliga tidsstämpel.

Observera att även ett mätvärde som inte är cachat kan vara fördröjt hos dataleverantören.

Kortet visar inte någon separat cacheindikator. Information om mätvärdets aktualitet finns i sensorns attribut.

## Historik och statistik

Den förbättrade cachehanteringen syftar till att minska onödiga avbrott i historiska grafer vid tillfälliga API-störningar.

Ett bibehållet mätvärde är dock inte en ny mätning och kan påverka historiska medelvärden och långtidsstatistik.

Integrationen interpolerar inte saknade mätvärden och återskapar inte historiska mätningar.

Se även [datakällor och begränsningar](data-and-limitations.md) och [sensorer och beräkningar](sensors.md).

## Uppgradering från tidigare version

Förbättringarna av cachehanteringen i v0.1.19 kräver inga ändringar av befintliga entity-ID:n eller dashboardens YAML-konfiguration.
