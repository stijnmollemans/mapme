# Spec: MapMe voor ontwikkelaars, en een export voor code en AI-modellen
Status: IN UITVOERING op opdracht van de PO (2026-12-22: "focus je meer op ontwikkelaars idem voor de applicatie en toepassing zelf, zorg ervoor dat je via de applicatie ook een export kan doen, die dan door de ontwikkelaars (of andere AI modellen) kan uitgelezen worden"). De uitwerking is van Claude; de PO kan ze nog aanpassen. · Gebaseerd op: intent.md (APPROVED) · Datum: 2026-12-22 · Product owner: Stijn

## 1. Wat ontbrak
| Bevinding in de bestaande exports | Aanpak |
|---|---|
| De JSON-export dient om opnieuw in te lezen. Signalen staan er niet in, de herkomst van cijfers ook niet. | X1 |
| Zonder ruwe tekst kan een ander programma de signalen niet meer zelf berekenen. | X1 |
| Een lezer die MapMe niet kent, weet niet wat een staptype of signaal betekent. | X2 |
| De export verwijst niet naar een schema. | X3 |
| Voor veel traces tegelijk bestaat alleen een lijst met signalen. | X5 |
| Het ingebouwde voorbeeld gaat over een kassabon met btw. | X6 |

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| X1 | **JSON voor code en AI** (`mapme.analysis/1`): vraag, antwoord, stappen met relaties en notities, signalen met een Engelse zin, herkomst van de cijfers en de beoordeling, in één bestand. |
| X2 | Het bestand legt zichzelf uit in het Engels (`guide`): wat het is, hoe je het leest, wat elke waarde betekent en wat de grenzen zijn. |
| X3 | Een **JSON Schema** met versie, op de site, via `mapme schema` en via `/api/schema/analysis`. Een wijziging die lezers breekt, krijgt een nieuw versienummer. |
| X4 | Te maken in het exportmenu, met `mapme convert --format analysis` en via de lokale API. |
| X5 | `mapme analyse --format jsonl` schrijft één volledige analyse per regel. |
| X6 | Startscherm, ingebouwd voorbeeld, README en demo richten zich op ontwikkelaars. |

## 3. Niet-functionele requirements
- **N3**: ruwe redeneertekst staat er alleen in na een expliciete keuze. `raw_reasoning_included` zegt of dat zo is.
- **Prompt injection**: teksten van een model of gebruiker kunnen opdrachten bevatten. De `guide` zegt de lezer dat hij ze
  als gegevens moet behandelen. Dat verkleint het risico, maar neemt het niet weg.
- **GDPR**: vraag, antwoord en naam van de beoordelaar kunnen persoonsgegevens zijn. MapMe verstuurt het bestand nergens heen.
- **N2**: de grenzen uit de disclaimer staan in `guide.limits`, met model, versie en parameters in `run` en `generator`.
- Dit bestand is niet opnieuw in te lezen; MapMe zegt dat en verwijst naar de JSON-export. Attributiegrafen hebben hun eigen export.

## 4. Acceptatiecriteria
1. Elke export voldoet aan het gepubliceerde schema, met en zonder ruwe tekst, ook voor de echte traces in `tests/fixtures/`.
2. De signalen in het bestand zijn dezelfde als in de app, ook zonder ruwe tekst.
3. Een beoordeling die na een wijziging verouderd is, is in het bestand als verouderd te herkennen.
