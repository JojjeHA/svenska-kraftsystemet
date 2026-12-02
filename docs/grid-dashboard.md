# Dashboard – Sveriges elsystem

Detta valfria Home Assistant-kort ersätter visuellt en äldre `vertical-stack` av `bar-card`, `entities` och nätfrekvensmätare. Det använder samma ljusblå, frostade design som `docs/nuclear-dashboard.yaml`.

## Förutsättningar

- Svenska kraftsystemet med befintliga sensorer från ENTSO-E och Fingrid (Fingrid kräver fungerande konfiguration/API-nyckel för frekvensvärdet).
- `custom:button-card` installerat som dashboard-resurs.
- Sensorernas entity-ID motsvarar dem i YAML; anpassa vid egna namnändringar.

## Användning

Öppna dashboarden i redigeringsläge, lägg till **Manuellt kort** och klistra in hela innehållet i [`grid-dashboard.yaml`](grid-dashboard.yaml). Ersätt därefter din *gamla dashboard-vertical-stack* om du vill undvika dubbla kort. Ändra inte Python-integrationen.

Kortet innehåller:

- Rapporterad produktion per kraftslag: kärnkraft, vattenkraft, vindkraft och övrigt (MW och andelar).
- Rapporterad elbalans: produktion, förbrukning och skillnad.
- Import, export och nettoexport (negativ nettoexport innebär nettoimport).
- Nordisk nätfrekvens från Fingrid med färgskala.

**Tolkning:** ENTSO-E:s rapporterade mätvärden kan vara fördröjda eller ofullständiga. Saknade mätvärden ska inte tolkas som noll. Produktion minus förbrukning är inte en tillförlitlig prognos över effektbrist. Frekvensmätaren är informativ, inte en säkerhetsfunktion.
