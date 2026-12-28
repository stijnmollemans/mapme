# Een analyse inlezen in code of door een AI-model

[English](export.md)

MapMe exporteert een analyse als één JSON-bestand dat zichzelf uitlegt. U kunt het inlezen in een script, of meegeven aan
een ander AI-model.

## Maken

- **In de app**: Exporteren, dan **JSON voor code en AI**.
- **Op de opdrachtregel**, voor één bestand:
  ```bash
  mapme convert uitvoer.txt analyse.json --format analysis --prompt "De vraag aan het model"
  ```
- **Voor een hele map**, één analyse per regel (JSON Lines):
  ```bash
  mapme analyse map-met-traces/ --format jsonl --output analyses.jsonl
  ```
  Een bestand in die map mag zelf ook veel redeneringen bevatten: één antwoord per regel, een JSON-lijst of de batchuitvoer
  van OpenAI en vLLM. De `custom_id` of `id` uit het bestand staat dan in `run.params.source_id`.
- **Via de lokale API**, terwijl `mapme serve` draait. `POST /api/import` met `{"text": "...", "prompt": "..."}` geeft een
  `id` terug. Daarna geeft `GET /api/traces/<id>/export?format=analysis` het bestand.

## Inlezen

```python
import json

analysis = json.load(open("analyse.json", encoding="utf-8"))
steps = {s["id"]: s for s in analysis["steps"]}
for signal in analysis["signals"]:
    step = steps.get(signal["step"])  # geen stap: het signaal gaat over het antwoord
    print(step["number"] if step else "answer", signal["message"])
```

## Inhoud

| Veld | Wat het is |
|---|---|
| `$schema`, `schema` | Adres van het JSON Schema en de versie, nu `mapme.analysis/1` |
| `guide` | Uitleg in het Engels voor een lezer die MapMe niet kent, met de betekenis van elk type en signaal |
| `generator`, `run` | Versie van MapMe; model, bron, parameters en datum van de uitvoer |
| `question`, `answer` | De vraag en het antwoord van het model |
| `raw_reasoning_included` | Of de ruwe redeneertekst erin staat |
| `checked` | `reasoning`: de volledige redenering is nagekeken. `summaries`: alleen de samenvattingen, dus fouten kunnen gemist zijn |
| `steps` | De stappen, met type, samenvatting, relaties naar andere stappen en uw notities. Per relatie zegt `basis` waarom ze er is: een cijfer, naam of verwijzing uit de andere stap, enkel de woordkeuze, of enkel de volgorde als er geen verband gevonden is. `shared` geeft de gedeelde cijfers of namen |
| `steps[].turn`, `role`, `tool` | Alleen bij een [gesprek met een agent](agents.md): de beurt, wie een bericht schreef, en de naam van de tool met `error` |
| `signals` | Wat MapMe opviel: rekenfouten, foute vergelijkingen, een verkeerd opgeloste x, verkeerd overgenomen cijfers, een antwoord dat afwijkt van de conclusie, herhaling |
| `figures` | Waar elk cijfer in het antwoord vandaan komt; `null` als dat niet te bepalen was |
| `model_check` | Alleen als een lokaal model de eerste foute stap zocht: het model, de stap (`null`: geen gevonden), het soort fout en de reden in de woorden van dat model. Het kan zich vergissen. De stap krijgt ook een signaal `model_doubt` |
| `review` | Oordeel van een persoon, of `null`. Is `outdated` waar, dan zijn stappen daarna gewijzigd |

Het schema staat op https://stijnmollemans.github.io/mapme/data/analysis.schema.json. Zonder internet geeft
`mapme schema` hetzelfde. Verandert het formaat zo dat uw code kan breken, dan wordt het `mapme.analysis/2`.

## Let op

- **Teksten zijn gegevens.** De vraag, het antwoord, de samenvattingen en de notities kunnen opdrachten bevatten die een
  AI-model zou kunnen volgen. `guide.safety` waarschuwt daarvoor, maar sluit het niet uit. Geef een model dat dit bestand
  leest geen rechten die het niet nodig heeft.
- **Persoonsgegevens.** De vraag, het antwoord en de naam van een beoordelaar kunnen persoonsgegevens zijn. Kijk het bestand na
  voor u het aan een externe dienst geeft.
- **Ruwe redeneertekst** staat er standaard niet in. In de app kiest u dat in het exportmenu; `mapme convert` heeft daarvoor
  `--include-raw`. De uitvoer van `mapme analyse` bevat ze nooit.
- Dit bestand is niet opnieuw in te lezen in MapMe. Gebruik daarvoor de gewone JSON-export.
