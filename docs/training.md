# Test and improve a model

[Nederlands](training.nl.md)

MapMe tests a model on your computer and writes files you can fine-tune it with. The training itself happens in another
program, such as [TRL](https://huggingface.co/docs/trl).

## One round

1. **Write down questions**, one JSON object per line. `expected` is the right answer and may be left out. Mark some with
   `"split": "test"`: those are for measuring and never end up in the training files.
   ```json
   {"question": "How much is 16 × 15?", "expected": 240}
   {"question": "How much is 17 × 15?", "expected": 255, "split": "test"}
   ```
2. **Test the model**:
   ```bash
   mapme test questions.jsonl --model qwen3:1.7b --runs 5 --output round1 --include-raw
   ```
3. **Review what is unclear.** Open a file from `round1/traces/` in the app, approve or reject it, and export it as JSON with
   raw text to the same folder, in place of the old file. Then:
   ```bash
   mapme dataset round1/traces --questions questions.jsonl --output round1-reviewed --include-raw
   ```
4. **Train** with `sft.jsonl`, `kto.jsonl` or `dpo.jsonl`.
5. **Test the new model** with the same questions into `round2`, and compare `summary.json` of both rounds for `test`.

For a model in vLLM or llama.cpp: `--adapter openai --base-url http://localhost:8000/v1`.

The app offers the same under **Earlier traces**, for all traces of the session. There are no expected answers there, so the
verdict comes from your review or from a signal.

## Files

| File | Contents | For |
|---|---|---|
| `results.jsonl` | Every run with `label` (right, wrong or `null`), `label_source`, signals and answer | Measuring |
| `summary.json` | Counts per model and per `split` | Comparing rounds |
| `sft.jsonl` | Right runs as `messages` | Supervised fine-tuning |
| `kto.jsonl` | `prompt`, `completion` and `label` | KTO |
| `dpo.jsonl` | `prompt`, a right run (`chosen`) and a wrong run (`rejected`) | DPO |

The last three are only written with `--include-raw`. DPO needs at least one right and one wrong run on the same question, so
use `--runs`.

```python
from datasets import load_dataset
from trl import DPOTrainer

data = load_dataset("json", data_files="round1/dpo.jsonl", split="train")
trainer = DPOTrainer(model="Qwen/Qwen3-1.7B", train_dataset=data)
```

## How MapMe judges

Your review comes first, then the expected answer, then the signals. When MapMe does not know, the verdict is `null` and the run
stays out of the training files. **No signal does not mean that an answer is right.** The exact rules are in
[spec-training.md](sdlc/spec-training.md) (in Dutch).

## Watch out

- **Check the chat template.** The reasoning is in the text between `<think>` tags. Some templates remove them, such as that of
  DeepSeek-R1, or expect the reasoning in a separate field, such as gpt-oss. Convert one example with your model's template
  and read it, or you will train without reasoning.
- **Training on a model's own output can also make it worse**, certainly after several rounds. Measure every round on the test
  questions, and add questions about something other than what you train.
- **A verdict based on signals can be wrong.** Check a sample. `label_source` tells where a verdict comes from.
- **Personal data and licence.** A model can remember training data. Remove personal data, and check whether the model's licence
  allows training on its output.
