# Intent: MapMe, de gedachtengang van een AI-model doorklikbaar maken
Status: DRAFT (beslissingen PO verwerkt, wacht op formele goedkeuring) · Opsteller: Stijn (met Claude) · Product owner: Stijn · Datum: 2026-12-20

## Probleem
Wie een antwoord van een AI-model krijgt, ziet zelden hoe het model daar kwam. Bij redenerende modellen staat
de "gedachtengang" als een lange, ongestructureerde tekst; de interne werking van het model is helemaal
onzichtbaar. Daardoor is het moeilijk om een antwoord te controleren, fouten in de redenering te vinden of
het gedrag van modellen te vergelijken en te documenteren.

## Voor wie
MapMe wordt een **open-source tool** voor iedereen die redeneringen van open-weight modellen wil begrijpen:
ontwikkelaars, onderzoekers en professionals die AI-uitvoer moeten controleren of verantwoorden (bv. audit, compliance).

## Gewenste uitkomst
Een gebruiker kiest een open-weight model, stelt een vraag, en krijgt de gedachtengang als **visuele, doorklikbare
kaart**: stappen, aannames, vertakkingen en conclusies als knopen, met per knoop de details (brontekst, tokens,
eventueel modelinterne signalen). De gebruiker kan de kaart verkennen, annoteren en **exporteren** voor verdere analyse.

## Buiten scope (voor de eerste versie)
- Gesloten modellen via API (alleen open-weight; uitbreidbaar later).
- Het trainen of finetunen van modellen.
- Garanties dat de getoonde redenering het werkelijke interne proces volledig weergeeft (zie Beperkingen).

## Beperkingen
- **Open-weight focus**: lokaal draaibaar (bv. via Ollama, llama.cpp, vLLM of Hugging Face Transformers).
- **Privacy (GDPR)**: prompts en uitvoer kunnen persoonsgegevens bevatten; standaard lokaal verwerken, geen
  ongevraagde telemetrie of uploads.
- **Transparantie (EU AI Act)**: de tool moet duidelijk maken dat een redeneertekst een modeluitvoer is en geen
  bewezen verklaring van het interne proces.
- **Hardware**: moet bruikbaar zijn op een gewone laptop met kleine modellen; grote modellen optioneel.
- Licenties van modellen respecteren (sommige open-weight licenties hebben gebruiksvoorwaarden).

## Succescriteria (voorstel, te bevestigen)
1. Een redeneertrace van een ondersteund model wordt binnen 10 seconden na het antwoord als kaart getoond.
2. Een gebruiker vindt in een test met 5 voorbeeldvragen de stap waar de redenering ontspoort, zonder de ruwe tekst te lezen.
3. Export naar JSON, CSV, GraphML, Markdown en PDF; JSON is verliesloos terug in te laden.
4. Werkt volledig offline met minstens twee open-weight modelfamilies.

## Beslissingen product owner (2026-12-20)
- **Gedachtengang**: versie 1 maakt een doorklikbare graaf van de redeneertekst (bv. `<think>`-blokken).
  Fase 2 voegt modelinterne werking toe via attributiegrafen (bv. Anthropic's `circuit-tracer`).
- **Vorm**: zowel een lokaal gehoste webapp als een desktopapp, op één gedeelde kern.
- **Export**: JSON, CSV, GraphML, Markdown en PDF-rapport.
- **Doelgroep**: open source.
- **Modellen in versie 1**: DeepSeek-R1, Qwen3, gpt-oss en andere populaire open-weight modellen, waaronder
  Amazon Ergo. Kleine varianten moeten op een laptop draaien; zeer grote modellen (bv. Ergo, 1,1 biljoen
  parameters) via een externe inference-server (vLLM, Ollama op een server).
