# Spec: MapMe fase 5, een analyse goed- of afkeuren
Status: APPROVED door de PO (2026-12-22: "beide ok voor mij", op de vraag of een medewerker een analyse mag goed- of afkeuren met naam en datum in het rapport). De uitwerking hieronder is van Claude. · Gebaseerd op: intent.md (APPROVED), voorstel uit spec-fase4.md §6 · Datum: 2026-12-22 · Product owner: Stijn

## 1. Doel
Wie een rapport leest, ziet of een mens de analyse heeft nagekeken, wie dat was en wanneer.

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| K1 | **Oordeel**: een persoon keurt een analyse goed of af, met naam en een optionele opmerking. MapMe vult datum en uur in. Een oordeel is in te trekken. |
| K2 | **Tonen**: in de app, in Markdown en PDF, en in de JSON-, CSV- en GraphML-export. |
| K3 | **Wijziging achteraf**: verandert daarna een staptype, notitie of samenvatting, dan blijft het oordeel staan met de melding dat de analyse gewijzigd is. |

## 3. Niet-functionele requirements
- **Geen handtekening**: MapMe controleert de naam niet. De app en het rapport zeggen dat. Het is dus geen elektronische handtekening.
- **GDPR**: de naam is een persoonsgegeven. Ze staat alleen in het geheugen van MapMe en in wat de gebruiker exporteert.
  Intrekken of wissen verwijdert ze uit MapMe, niet uit eerder gemaakte exports.
- **Datamodel**: `mapme.trace/3` voegt een optioneel veld `review` toe. Een trace zonder oordeel houdt het oude schema en
  blijft leesbaar voor oudere versies; een trace met oordeel niet.
- Een variant ("wat als") neemt het oordeel van het origineel niet over.

## 4. Acceptatiecriteria
1. Een goedgekeurde analyse toont naam, datum en opmerking in de app en in elke export, en behoudt ze na opnieuw inlezen.
2. Een wijziging na het oordeel is zichtbaar in de app en in elke export.
3. Een naam of opmerking kan geen opmaak, link of formule in een export binnensmokkelen.
