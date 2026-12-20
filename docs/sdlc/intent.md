# Intent: MapMe, de gedachtengang van een AI-model doorklikbaar maken
Status: DRAFT · Opsteller: Stijn (met Claude) · Product owner: Stijn · Datum: 2026-12-20

## Probleem
Wie een antwoord van een AI-model krijgt, ziet zelden hoe het model daar kwam. Bij redenerende modellen staat
de "gedachtengang" als een lange, ongestructureerde tekst; de interne werking van het model is helemaal
onzichtbaar. Daardoor is het moeilijk om een antwoord te controleren, fouten in de redenering te vinden of
het gedrag van modellen te vergelijken en te documenteren.

## Voor wie
- Primair: analisten en professionals die AI-uitvoer moeten controleren of verantwoorden (bv. audit, compliance).
- Secundair: ontwikkelaars en onderzoekers die open-weight modellen evalueren of vergelijken.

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
3. Export naar minstens JSON en CSV, verlies- en eenduidig terug in te laden.
4. Werkt volledig offline met minstens twee open-weight modelfamilies.

## Open vragen voor de product owner
1. **Wat betekent "gedachtengang"?** Dit bepaalt de hele architectuur:
   - (A) *Redeneertekst*: de zichtbare denkstappen van redeneermodellen (bv. `<think>`-blokken van DeepSeek-R1,
     Qwen3, gpt-oss), opgesplitst en gestructureerd tot een graaf. Haalbaar op een laptop.
   - (B) *Modelinterne werking*: attributiegrafen, attentie, logit lens. Anthropic heeft hiervoor de open-source
     bibliotheek `circuit-tracer` vrijgegeven (werkt met o.a. Gemma en Llama). Zwaarder, vraagt vaak een GPU.
   - (C) Beide, gefaseerd. **Voorstel: C, met A als eerste versie en B als tweede fase.**
2. **Vorm**: webapp in de browser (lokaal gehost) of desktopapp?
3. **Exportformaten**: naast JSON en CSV ook GraphML (voor netwerkanalyse), Markdown of PDF-rapport?
4. **Doelgroep eerst**: bouwen we voor jouw eigen analysewerk, voor klanten, of als open-source tool?
5. **Welke modellen** moeten zeker in versie 1 werken?
