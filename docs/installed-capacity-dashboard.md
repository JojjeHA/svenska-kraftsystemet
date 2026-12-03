# Dashboard – Nyttjandegrad av installerad effekt

Ett nytt, fristående Home Assistant-kort för **Svenska kraftsystemet v0.1.18 beta** med samma frostade ljusblå design som övriga dashboardkort.

## Installation

Installera [custom:button-card](https://github.com/custom-cards/button-card) och använd Svenska kraftsystemet **v0.1.18-beta.2 eller senare** med dess nio nya ENTSO-E 14.1.B-sensorer. I Home Assistant, skapa ett **Manuellt kort** och klistra in hela [installed-capacity-dashboard.yaml](installed-capacity-dashboard.yaml). Kontrollera eventuella lokalt ändrade entity-ID.

## Visade värden

För **kärnkraft, vattenkraft, vindkraft och övrig produktion** visas rapporterad produktion (MW), rapporterad installerad effekt (MW), indikativ nyttjandegrad (%) och en visuell stapel. Överst visas Sveriges sammanlagda **rapporterade** installerade effekt och antalet inrapporterade produktionsenheter. Alla värden och staplar är klickbara och öppnar Home Assistants **More info** med sensorns historik och attribut.

Beräkning: `nyttjandegrad = rapporterad produktion / rapporterad installerad effekt × 100`. Okänd produktion visas `—`, inte 0. Procentsiffror över 100 % döljs inte, men stapeln begränsas visuellt till 100 %.

## Viktig begränsning

ENTSO-E 14.1.B omfattar **rapporterade produktionsenheter**, normalt omkring 100 MW och större. Mindre enheter kan förekomma, men fullständig nationell täckning är inte garanterad. Rapporterad installerad effekt kan därför understiga Sveriges faktiska kapacitet och procentsiffrorna är **indikativa**, inte nationella kapacitetsfaktorer.

Installerad effekt uppdateras normalt veckovis och kan återställas från en verifierad cache för samma rapporteringsår efter omstart. Aktuell produktion kommer från den separata kvartstimmesserien och kan saknas under ENTSO-E-störningar. Se [sensorer](sensors.md) och [databegränsningar](data-and-limitations.md).
