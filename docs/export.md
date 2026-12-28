# Read an analysis in code or with an AI model

[Nederlands](export.nl.md)

MapMe exports an analysis as one JSON file that explains itself. Read it in a script, or give it to another AI model.

## Create it

- **In the app**: Export, then **JSON for code and AI**.
- **On the command line**, for one file:
  ```bash
  mapme convert output.txt analysis.json --format analysis --prompt "The question to the model"
  ```
- **For a whole folder**, one analysis per line (JSON Lines):
  ```bash
  mapme analyse folder-with-traces/ --format jsonl --output analyses.jsonl
  ```
  A file in that folder may itself hold many runs: one response per line, a JSON list, or the batch output of OpenAI and
  vLLM. The `custom_id` or `id` from the file is then in `run.params.source_id`.
- **Through the local API**, while `mapme serve` runs. `POST /api/import` with `{"text": "...", "prompt": "..."}` returns an
  `id`. Then `GET /api/traces/<id>/export?format=analysis` gives the file.

## Read it

```python
import json

analysis = json.load(open("analysis.json", encoding="utf-8"))
steps = {s["id"]: s for s in analysis["steps"]}
for signal in analysis["signals"]:
    step = steps.get(signal["step"])  # no step: the signal is about the answer
    print(step["number"] if step else "answer", signal["message"])
```

## What is in it

| Field | What it is |
|---|---|
| `$schema`, `schema` | Address of the JSON Schema, and the version, now `mapme.analysis/1` |
| `guide` | Explanation for a reader that does not know MapMe, with the meaning of every type and signal |
| `generator`, `run` | Version of MapMe; model, source, parameters and date of the output |
| `question`, `answer` | The question and the model's answer |
| `raw_reasoning_included` | Whether the raw reasoning text is in the file |
| `checked` | `reasoning`: the full reasoning was checked. `summaries`: only the summaries were, so mistakes can be missed |
| `steps` | The steps, with type, summary, relations to other steps and your notes. For each relation `basis` says why it is there: a figure, a name or a reference taken over from the other step, only the wording, or only the order when no link was found. `shared` lists the shared figures or names |
| `steps[].turn`, `role`, `tool` | Only in an [agent run](agents.md): the turn, who wrote a message, and the name of the tool with `error` |
| `signals` | What MapMe noticed: wrong calculations and comparisons, a wrongly solved x, figures copied wrongly, an answer that differs from the conclusion, repetition |
| `figures` | Where every figure in the answer comes from; `null` when that could not be determined |
| `model_check` | Only when a local model looked for the first wrong step: the model, the step (`null`: none found), the kind of mistake and the reason in the words of that model. It can be wrong. The step also gets a signal `model_doubt` |
| `review` | A person's verdict, or `null`. When `outdated` is true, steps were changed after it |

The schema is at https://stijnmollemans.github.io/mapme/data/analysis.schema.json. Without internet, `mapme schema` prints the
same. If the format changes in a way that can break your code, it becomes `mapme.analysis/2`.

## Watch out

- **Texts are data.** The question, answer, summaries and notes can contain instructions that an AI model might follow.
  `guide.safety` warns about that but cannot prevent it. Do not give a model that reads this file rights it does not need.
- **Personal data.** The question, the answer and the name of a reviewer can be personal data. Check the file before you give
  it to an external service.
- **Raw reasoning text** is left out by default. In the app you choose it in the export menu; `mapme convert` has
  `--include-raw`. The output of `mapme analyse` never contains it.
- MapMe cannot read this file back. Use the plain JSON export for that.
