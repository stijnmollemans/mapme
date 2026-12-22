# Spec: MapMe, testresultaten en trainingsdata
Status: IN UITVOERING op opdracht van de PO (2026-12-22: "zorg ook voor een output van tests, die kan helpen om de modellen te verbeteren en recursief te trainen"). De uitwerking is van Claude; de PO kan ze nog aanpassen. · Gebaseerd op: intent.md (APPROVED), spec-export.md · Datum: 2026-12-22 · Product owner: Stijn

## 1. Doel
Een ontwikkelaar test een model, traint het bij met de resultaten, en test opnieuw om te zien of het beter wordt. MapMe
levert de tests en de bestanden. Trainen gebeurt met een ander programma; intent.md houdt dat buiten MapMe.

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| T1 | **`mapme test`** stelt een bestand met vragen aan een model op deze computer, een of meer keren per vraag, en bewaart elke trace. |
| T2 | **Oordeel per run**: juist, fout of onbekend, met de reden. Een beoordeling door een persoon gaat voor, dan het verwachte antwoord, dan signalen. |
| T3 | **`results.jsonl`** en **`summary.json`**: elke run met oordeel en signalen, en de tellingen per model, om rondes te vergelijken. |
| T4 | **Trainingsbestanden** in de formaten die [TRL beschrijft](https://huggingface.co/docs/trl/dataset_formats): SFT (juiste runs), KTO (juist of fout) en DPO (een juiste en een foute run op dezelfde vraag). |
| T5 | **`mapme dataset`** maakt dezelfde bestanden uit bestaande traces, ook met beoordelingen uit de app en "wat als"-varianten. |
| T6 | **In de app**: alle traces van de sessie als zip, onder Eerdere traces. |
| T7 | **Testvragen apart**: een vraag met `split: test` komt nooit in een trainingsbestand. |

## 3. Regels voor het oordeel
- Geen signaal is geen reden voor "juist". Zo'n run is onbekend en komt niet in de trainingsbestanden.
- Signalen maken een run alleen fout als het antwoord ontbreekt, de eigen conclusie tegenspreekt of op een foute berekening
  steunt. Herhaling, of een fout die het model zelf verbetert, volstaat niet.
- Een juist antwoord dat op een foute berekening steunt, is onbekend. Een model zou anders de foute weg leren.
- Alleen een cijfer kan afwijken van het verwachte antwoord. Een antwoord in andere woorden is onbekend.
- Een beoordeling waarna stappen zijn gewijzigd, telt niet mee.

## 4. Niet-functionele requirements
- **N1**: `mapme test` werkt alleen met een server op deze computer en weigert cloudmodellen.
- **N3**: de trainingsbestanden bevatten ruwe redenering en worden alleen gemaakt na een expliciete keuze.
- **GDPR**: vragen en antwoorden kunnen persoonsgegevens bevatten. De naam van een beoordelaar staat in geen van deze bestanden.
- Een bestaande map met resultaten wordt niet overschreven.

## 5. Acceptatiecriteria
1. SFT-, KTO- en DPO-trainers van TRL lezen de bestanden en doen er een trainingsstap mee (workflow **Live models**).
2. Op de echte runs in `tests/fixtures/` klopt elk gegeven oordeel met de controle met de hand.
3. Geen enkele vraag met `split: test` staat in een trainingsbestand.
