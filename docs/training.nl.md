# Een model testen en verbeteren

[English](training.md)

MapMe test een model op uw computer en maakt bestanden waarmee u het kunt bijtrainen. Het trainen zelf doet u met een ander
programma, zoals [TRL](https://huggingface.co/docs/trl).

## Een ronde

1. **Schrijf vragen op**, één JSON-object per regel. `expected` is het juiste antwoord en mag ontbreken. Zet een deel op
   `"split": "test"`: die vragen dienen om te meten en komen nooit in de trainingsbestanden.
   ```json
   {"question": "Hoeveel is 16 × 15?", "expected": 240}
   {"question": "Hoeveel is 17 × 15?", "expected": 255, "split": "test"}
   ```
2. **Test het model**:
   ```bash
   mapme test vragen.jsonl --model qwen3:1.7b --runs 5 --output ronde1 --include-raw
   ```
3. **Kijk na wat onduidelijk is.** Open een bestand uit `ronde1/traces/` in de app, keur het goed of af, en exporteer het als
   JSON met ruwe tekst naar dezelfde map, in plaats van het oude bestand. Daarna:
   ```bash
   mapme dataset ronde1/traces --questions vragen.jsonl --output ronde1-nagekeken --include-raw
   ```
4. **Train** met `sft.jsonl`, `kto.jsonl` of `dpo.jsonl`.
5. **Test het nieuwe model** met dezelfde vragen naar `ronde2`, en vergelijk `summary.json` van beide rondes voor `test`.

Voor een model in vLLM of llama.cpp: `--adapter openai --base-url http://localhost:8000/v1`.

In de app staat hetzelfde onder **Eerdere traces**, voor alle traces van de sessie. Daar zijn geen verwachte antwoorden, dus
het oordeel komt van uw beoordeling of van een signaal.

## Bestanden

| Bestand | Inhoud | Voor |
|---|---|---|
| `results.jsonl` | Elke run met `label` (juist, fout of `null`), `label_source`, signalen en antwoord | Meten |
| `summary.json` | Tellingen per model en per `split` | Rondes vergelijken |
| `sft.jsonl` | Juiste runs als `messages` | Supervised fine-tuning |
| `kto.jsonl` | `prompt`, `completion` en `label` | KTO |
| `dpo.jsonl` | `prompt`, een juiste (`chosen`) en een foute run (`rejected`) | DPO |

De laatste drie zijn er alleen met `--include-raw`. DPO vraagt minstens één juiste en één foute run op dezelfde vraag; gebruik
daarom `--runs`.

```python
from datasets import load_dataset
from trl import DPOTrainer

data = load_dataset("json", data_files="ronde1/dpo.jsonl", split="train")
trainer = DPOTrainer(model="Qwen/Qwen3-1.7B", train_dataset=data)
```

## Hoe MapMe oordeelt

Uw beoordeling gaat voor, dan het verwachte antwoord, dan de signalen. Weet MapMe het niet, dan is het oordeel `null` en komt de
run niet in de trainingsbestanden. **Geen signaal betekent niet dat een antwoord juist is.** De precieze regels staan in
[spec-training.md](sdlc/spec-training.md).

## Let op

- **Controleer het chatsjabloon.** De redenering staat in de tekst tussen `<think>`-tags. Sommige sjablonen halen ze weg, zoals dat
  van DeepSeek-R1, of verwachten ze in een apart veld, zoals gpt-oss. Zet één voorbeeld om met het sjabloon van uw model en
  lees het na, anders traint u zonder redenering.
- **Trainen op eigen uitvoer kan een model ook slechter maken**, zeker na meerdere rondes. Meet elke ronde op de testvragen,
  en voeg ook vragen toe over iets anders dan wat u traint.
- **Een oordeel op basis van signalen kan fout zijn.** Kijk een steekproef na. Met `label_source` ziet u waar het vandaan komt.
- **Persoonsgegevens en licentie.** Een model kan trainingsdata onthouden. Haal persoonsgegevens eruit, en kijk na of de licentie van
  het model trainen met zijn uitvoer toelaat.
