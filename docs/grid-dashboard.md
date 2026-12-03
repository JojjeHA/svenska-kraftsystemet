# Dashboard – Sveriges elsystem

Detta valfria Home Assistant-kort använder samma frostade blå design som de övriga exemplen och kräver [custom:button-card](https://github.com/custom-cards/button-card).

## Användning

Öppna din dashboard i redigeringsläge, lägg till **Manuellt kort** och klistra in den kompletta filen [grid-dashboard.yaml](grid-dashboard.yaml). Anpassa entity-ID om de har döpts om i Home Assistant. Ingen Python-ändring krävs.

Kortet visar rapporterad produktion per kraftslag (MW och andel), elförbrukning, produktion minus förbrukning, import, export, nettoexport och nordisk nätfrekvens.

**More info:** Produktionsvärden, procentandelar, staplar, elbalans, fysiska flöden och frekvensmätaren är klickbara och öppnar motsvarande sensor med historik och attribut. Historiken beror på Home Assistants Recorder-inställningar.

**Tolkning:** ENTSO-E:s data kan fördröjas eller saknas. Från v0.1.18 beta krävs att produktion och förbrukning har samma rapporterade kvart för att visa differensen. Vid olika tidsstämplar blir differensen unavailable/`—` i stället för en missvisande siffra. Saknade mätvärden ersätts aldrig med 0. Denna differens är inte en prognos för effektbrist.
