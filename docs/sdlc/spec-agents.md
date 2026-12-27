# Spec: redeneringen van agents
Status: APPROVED door de PO (2026-12-27: "ja en voeg de functionaliteiten toe, waar het meest ontbreekt", op de lijst met "ondersteuning voor agents"). De uitwerking hieronder is van Claude. · Gebaseerd op: intent.md, de onafhankelijke beoordeling van 0.2.0 (punt 5) · Datum: 2026-12-27 · Product owner: Stijn

## 1. Aanleiding
Een agent werkt in beurten: het model redeneert, roept een tool aan, leest het resultaat en gaat verder. MapMe 0.2.0
weigert zulke gesprekken, of laat de aanroepen stil weg. Een ontwikkelaar ziet dan niet op welk resultaat een antwoord
steunt, of een tool een fout gaf en of de agent in rondjes draait.

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| A1 | **Inlezen**: een gesprek met `messages` (OpenAI, Ollama, Anthropic), een kale lijst berichten, één bericht per regel, een antwoord of item-lijst van de OpenAI Responses API, en Harmony-tekst (gpt-oss) met aanroepen. Ook een los modelantwoord met `tool_calls`, gestreamd of niet, en `<tool_call>`-tags in de tekst. |
| A2 | **Eén gesprek is één trace.** De vraag is het eerste bericht van de gebruiker, het antwoord is de tekst van het model na de laatste aanroep. Eindigt het gesprek op iets anders, dan is er geen antwoord. |
| A3 | **Staptypes**: naast de redeneerstappen zijn er *bericht* (gebruiker, systeem of een tussentijds antwoord), *toolaanroep* en *toolresultaat*. Elke stap heeft een beurtnummer. |
| A4 | **Relaties**: een resultaat hoort bij zijn aanroep (*resultaat van*), op id, anders op naam en volgorde. De stap na een reeks resultaten volgt uit elk van die resultaten. |
| A5 | **Signalen**: een tool geeft een fout; een aanroep heeft geen resultaat; dezelfde aanroep gaf nog eens hetzelfde resultaat. |
| A6 | **Herkomst van cijfers**: "uit een toolresultaat", met de stap. Een cijfer in het antwoord dat nergens voorkomt, blijft een signaal. |
| A7 | **Geen valse controles**: tekst van de gebruiker, het systeem en tools wordt niet nagerekend en telt niet als herhaling van het model. |
| A8 | **Tonen**: de app groepeert per beurt en kan een beurt inklappen. Lijst, details, rapporten en alle exports tonen beurt en tool. |
| A9 | **Nooit stil weglaten**: een onbekende rol of een gesprek zonder uitvoer van het model geeft een fout. Een afbeelding of ander blok wordt een vermelding zoals `[image]`. |

## 3. Niet-functionele requirements
- **N3**: volledige argumenten, resultaten en systeemberichten zijn ruwe tekst en staan achter de bestaande keuze. De samenvatting
  is ingekort. Waarden die eruitzien als een sleutel of wachtwoord worden daarin vervangen door `***`. Dat vangt de gewone
  schrijfwijzen, niet alle.
- **Lokaal**: MapMe voert nooit een tool uit en maakt geen verbinding.

## 4. Datamodel
`mapme.trace/5` voegt per stap `turn`, `role` en `tool` (`name`, `error`) toe. Het wordt alleen gebruikt voor een gesprek met
beurten; andere traces behouden hun formaat. `mapme.analysis/1` krijgt dezelfde velden, alleen bij zulke gesprekken.

## 5. Buiten deze spec
- Zelf een agent draaien of tools uitvoeren.
- "Wat als", interne invloed en trainingsbestanden voor agents. Die gaan uit van één vraag en één redenering, dus MapMe
  weigert ze hier of slaat ze over.
- Logformaten van LangSmith, Phoenix, MLflow en OpenTelemetry.
- Beoordelen of de juiste tool gekozen is.

## 6. Acceptatiecriteria
1. Hetzelfde gesprek in de vormen van OpenAI, Ollama, Anthropic, Responses en Harmony geeft dezelfde stappen en relaties.
2. Export naar JSON en opnieuw inlezen geeft dezelfde trace, met en zonder ruwe tekst.
3. Bestaande traces krijgen byte voor byte hetzelfde formaat als voorheen. Bestaande tests slagen ongewijzigd.
4. App in drie talen, rapporten, CSV en GraphML tonen beurten en tools.
