# Spec: meer soorten redeneerfouten vinden
Status: IN UITVOERING op opdracht van de PO (2026-12-27: "ja en voeg de functionaliteiten toe, waar het meest ontbreekt"). De uitwerking is van Claude; de PO kan ze nog aanpassen of schrappen. · Gebaseerd op: intent.md (APPROVED), onafhankelijke beoordeling van 0.2.0 (2026-12-27) · Datum: 2026-12-27 · Product owner: Stijn

## 1. Aanleiding
In de beoordeling meldde MapMe 1 van 16 foute redeneringen. Haakjes, machten, breuken, "x% van y", eenheden en
berekeningen in woorden werden overgeslagen. Logica, code en feiten controleert het niet.

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| E1 | **Formules**: narekenen met haakjes, machten, LaTeX-breuken, wortels, faculteit, binomiaal en `mod`, ook in een keten (`2 × (3 + 4) = 2 × 7 = 15`). |
| E2 | **Woorden en procenten**: "16 times 15 is 250", "15% van 80 is 14", "3/4 of 20", in Nederlands, Engels en Frans. |
| E3 | **Eenheden**: "6 boxes × 12 eggs/box = 70 eggs". Een verschil dat een omrekening kan zijn (60, 24, 1000 …) geeft geen signaal. |
| E4 | **Vergelijkingen van getallen**: "9.11 is larger than 9.9". Versienummers tellen niet mee. |
| E5 | **Opsomming in woorden**: "200, 400, 800. Adding those up gives 1500". |
| E6 | **Eén onbekende**: een oplossing die niet volgt uit de vergelijking ervoor ("3x = 15, dus x = 6"). |
| E7 | **Verkeerd overgenomen**: een cijfer uit de vraag dat terugkomt met omgewisselde cijfertekens (48 GB wordt 84 GB). |
| E8 | **Omgedraaide keuze**: de conclusie kiest optie A of "ja", het antwoord optie B of "nee". |
| E9 | **Meting**: `scripts/benchmark.py` meet trefkans en vals alarm op ProcessBench, in een helft voor ontwikkeling en een helft voor controle. |
| E10 | **Nakijken door een model**: op verzoek zoekt een redeneermodel in Ollama op deze computer de eerste foute stap, ook in logica, code en feiten. Zonder oordeel volgt een foutmelding, nooit "geen fout gevonden". |
| E11 | **Eerst meten**: E10 komt er alleen als het model op ProcessBench duidelijk beter doet dan raden. |

E1, E2, E3 en E5 geven het signaal `arithmetic`, E8 `answer_mismatch`. Nieuw zijn `comparison`, `equation` en `misquoted`.

## 3. Niet-functionele requirements
- **Precisie boven volledigheid** blijft gelden (spec-fase3 §3). Een formule telt alleen als beide kanten volledig uit
  getallen bestaan. Een veronderstelling ("if 3 > 5") of een ontkenning ("is false") geeft geen signaal.
- **N3**: een signaal bevat alleen getallen, operatoren, de letter van een onbekende of de naam van een optie.
- **N3 bij E10**: de reden is een tekst van het nakijkende model, van hoogstens 200 tekens, zoals een samenvatting door een model.
- **N1 bij E10**: alleen de lokale Ollama; een cloudmodel wordt geweigerd.
- **N1**: offline, vaste regels, geen `eval`. Vijandige invoer van 200.000 tekens blijft binnen seconden.

## 4. Datamodel
Voor E1 tot E9 wijzigt het traceschema niet. `mapme.analysis/1` krijgt drie soorten signalen bij.

E10 bewaart het oordeel als `check` in de trace (`mapme.trace/6`, alleen als er een oordeel is) en als `model_check` in
`mapme.analysis/1`. Het staat los van de notities en de beoordeling van de gebruiker. Een foute stap geeft ook het signaal
`model_doubt`.

## 5. Acceptatiecriteria
1. De testgevallen van de beoordeling die met vaste regels te vinden zijn, geven een signaal.
2. De nagekeken echte redeneringen in `tests/fixtures/live/` geven nog altijd geen signaal.
3. Trefkans en vals alarm zijn gemeten op een openbare testset, op de helft die niet voor de regels gebruikt is.

### Resultaat
- Criterium 1: 12 van de 16 testgevallen geven nu een signaal (eerder 1). De regels zijn met deze gevallen gebouwd, dus dit
  is geen maat voor de trefkans. Een fout in logica, code, feiten en bits tegenover bytes blijft onopgemerkt.
- Criterium 2: gehaald. In een echte run van DeepSeek-R1 1.5B vond MapMe er een fout bij: vijf wachttijden, samen
  6200 ms, die het model op 5800 ms uitkwam.
- Criterium 3: gemeten op [ProcessBench](https://huggingface.co/datasets/Qwen/ProcessBench) (Apache 2.0): 3400 oplossingen
  van wiskundevragen, waarin mensen de eerste foute stap aanduidden. Hieronder de helft waarvan geen voorbeelden bekeken
  zijn bij het schrijven van de regels.

| Controlehelft | Regels van 0.2.0 | Nieuwe regels |
|---|---|---|
| Foute oplossingen met een signaal vanaf de foute stap | 36 van 1124 (3%) | 120 van 1124 (11%) |
| Eerste signaal precies op de foute stap | 15 (1%) | 50 (4%) |
| Juiste oplossingen met vals alarm | 1 van 606 | 5 van 606 (0,8%) |

- MapMe mist dus 89% van de foute oplossingen. In een steekproef uit de ontwikkelhelft waren de gemiste
  stappen bijna allemaal fouten in logica of algebra; die vindt een vaste rekenregel niet.
- In de ontwikkelhelft kregen 6 berekeningen een signaal in stappen die de testset juist noemt. Alle 6 kloppen echt niet,
  zoals 6084 × 6084 = 36.997.536 (juist is 37.015.056).
- Niet gemeten: code, feiten, Nederlands en Frans. Alle cijfers: `docs/sdlc/data/fouten-meting.json`. Opnieuw meten doet de
  workflow **Benchmark**, op verzoek en bij een pull request over deze regels.

### Resultaat van E10 en E11
Gemeten op GitHub-runners met 4 processorkernen, met evenveel foute als juiste oplossingen van hoogstens 4000 tekens.

| Model | Foute oplossingen gevonden | Precies de foute stap | Juiste met vals alarm | Geen oordeel |
|---|---|---|---|---|
| Qwen3 1.7B, zonder nadenken | 24 van 40 | 14 | 25 van 40 | 3 |
| Qwen3 4B, zonder nadenken | 0 van 38 | 0 | 0 van 38 | 2 |
| Qwen3 8B, zonder nadenken | 9 van 14 | 5 | 7 van 14 | 0 |
| Qwen3 4B, met nadenken, ontwikkelhelft | 24 van 38 | 21 | 4 van 38 | 7 |
| **Qwen3 4B, met nadenken, controlehelft** | **26 van 36** | **23** | **4 van 36** | **10** |

- Zonder nadenken is het raden. MapMe laat het model daarom altijd eerst redeneren.
- Met nadenken duurt het gemiddeld 12 minuten per oplossing zonder grafische kaart.
- De steekproef is klein: het verschil met de vaste regels is duidelijk, het precieze percentage niet.
- In het echt zijn er meestal meer juiste dan foute redeneringen. Dan is een groter deel van de signalen een vals alarm.
- Alle cijfers: `docs/sdlc/data/model-meting.json`. Opnieuw meten: `scripts/benchmark.py --model`.

## 6. Open
- Niet gemeten met een model: logica buiten wiskunde, code, feiten, Nederlands en Frans, lange redeneringen en andere modellen.
- Gesprekken met een agent kan het model nog niet nakijken.
