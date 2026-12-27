# Spec: reeksen en batchbestanden correct inlezen
Status: IN UITVOERING op opdracht van de PO (2026-12-27: "ja en voeg de functionaliteiten toe, waar het meest ontbreekt", op de vraag om de fout met de batchbestanden te herstellen). De uitwerking is van Claude; de PO kan ze nog aanpassen. · Gebaseerd op: intent.md (APPROVED) · Datum: 2026-12-27 · Product owner: Stijn

## 1. Wat misging in 0.2.0
| Bestand | Resultaat |
|---|---|
| Batchuitvoer van OpenAI met drie foute sommen | "0 stappen, geen signalen", afsluitcode 0, ook met `--fail-on-signals` |
| Drie antwoorden in JSON Lines | Samengevoegd tot één redenering, met een som die in geen enkel antwoord stond |
| Antwoord zonder inhoud | "geen signalen" |

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| R1 | Elk antwoord in een bestand is een eigen redenering: JSON Lines, een JSON-lijst, objecten onder elkaar, meerdere `choices`, en MapMe-exports per regel. |
| R2 | De batchuitvoer van OpenAI en vLLM (`custom_id`, `response.body`) wordt gelezen. Een mislukte aanvraag wordt gemeld. |
| R3 | Eén stream blijft één redenering; meerdere streams na elkaar worden er meerdere. |
| R4 | Wat niet herkend, beschadigd of leeg is, geeft een fout met het nummer en afsluitcode 1. De rest wordt wel gecontroleerd. |
| R5 | De vraag (`prompt`, `question`) en het `id` uit het bestand gaan mee. |
| R6 | De app opent alle redeneringen, toont de eerste en meldt hoeveel er gelezen zijn en hoeveel niet. Boven 100 weigert ze en verwijst ze naar `mapme analyse`. |

## 3. Grenzen
- **N3**: een foutmelding citeert nooit de invoer. Ze noemt alleen het nummer en de reden.
- Gesprekken met `messages` geven een duidelijke fout. Ze horen bij de ondersteuning voor agents.
- De Responses API van OpenAI (`output`) wordt niet gelezen en geeft een fout.
- Een Ollama-stream die is afgebroken en in hetzelfde bestand door een andere gevolgd wordt, is niet te onderscheiden van één stream.

## 4. Acceptatie
`tests/test_series.py`. De bestaande tests voor losse antwoorden en streams blijven ongewijzigd slagen.
