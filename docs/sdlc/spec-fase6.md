# Spec: MapMe fase 6, eerlijkere invloed per stap
Status: APPROVED door de PO (2026-12-22: "ja", op het voorstel "Eerlijkere invloed per stap in MapMe"). De uitwerking hieronder is van Claude. · Gebaseerd op: spec-fase2.md G5 en G6, oordeel van de PO over SC4 · Datum: 2026-12-22 · Product owner: Stijn

## 1. Aanleiding
De PO keurde bij SC4 vraag 4 (btw op een boek) af: de verworpen gok "21 procent" kreeg 31% invloed, de correctie
"6 procent" 19%. MapMe telde alle verbindingen van een stap, ook als ze nauwelijks bij het antwoord uitkomen.

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| L1 | **Weging naar het antwoord**: het aandeel van een stap is de som van de paden in de graaf van haar tokens naar het verklaarde token. Per knoop tellen de binnenkomende verbindingen samen voor 1. |
| L2 | **Effect per stap**: MapMe laat elke eerdere stap een keer weg en meet opnieuw de kans op het verklaarde token. Verdubbelt de kansverhouding zonder de stap, dan "werkt tegen"; halveert ze, dan "helpt"; anders "weinig effect". Onder 2 procentpunt verschil is het altijd "weinig effect". |
| L3 | **Gespreksvorm**: het model krijgt de vraag en de redenering in zijn eigen gespreksvorm, met de redenering in het denkgedeelte. |
| L4 | **Begin van het antwoordwoord**: verklaard wordt het eerste token van het laatste woord van de stap, of van het getal als daar hoogstens twee woorden na komen ("6 procent"). |
| L5 | **Oude analyses** blijven leesbaar. App en rapport vermelden dat ze met de oude weging gemaakt zijn. |

## 3. Niet-functionele requirements
- **N3**: het effect bevat alleen stap-id's en kansen, nooit het verklaarde token of andere ruwe tekst.
- **Lokaal**: er komt geen netwerkverkeer bij.
- **Rekentijd**: een extra doorgang van het model per eerdere stap, zonder attributie.

## 4. Datamodel en export
- `mapme.trace/4` voegt `internals.step_effects` toe: per stap de kans op het verklaarde token, en die kans zonder elke
  eerdere stap. Het schema wordt alleen gebruikt als dat veld gevuld is; anders blijft het oude schema behouden.
- CSV: een extra bestand `step_effects.csv`. Markdown en PDF tonen het effect bij de opmerking.

## 5. Beperkingen
- Een stap weglaten verandert de tekst. Het toont wat het model doet zonder die zin, niet hoe het intern redeneert.
- Bij een getal van meer cijfers wordt alleen het eerste cijfer verklaard. "21" en "24" zijn dan niet te onderscheiden.
- De grens (een factor 2) is gekozen op vijf vragen en een klein model.

## 6. Acceptatiecriteria
1. Bij het boek weegt de correctie zwaarder dan de gok, en krijgt de gok "werkt tegen".
2. De afleider heeft bij de vijf vragen het kleinste aandeel van de drie stappen, en krijgt geen label.
3. Dezelfde controles gebeuren op minstens vijf nieuwe vragen, met de uitkomst in het testverslag.
4. De PO beoordeelt de vijf vragen opnieuw en geeft minstens 4 keer ja.
5. Oude analyses blijven leesbaar, met de vermelding uit L5. Alle bestaande tests slagen ongewijzigd.
