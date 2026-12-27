# Getting started

MapMe reads the reasoning of an open-weight model, recalculates the sums in it and points at the steps that deserve a
second look. This page takes you from installing it to a check in CI. You need no model to try it.

## Install

| You want | Do this |
|---|---|
| The app | Download an installer from the [releases page](https://github.com/stijnmollemans/mapme/releases). It needs nothing else. |
| The `mapme` command | Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Git](https://git-scm.com/downloads), then run the command below. uv downloads Python when it is missing. |
| To work on MapMe itself | Follow [CONTRIBUTING.md](../CONTRIBUTING.md#english). |

```bash
uv tool install git+https://github.com/stijnmollemans/mapme
mapme --version
```

If the shell does not find `mapme`, run `uv tool update-shell` and open a new terminal. Update with
`uv tool upgrade mapme` and remove it with `uv tool uninstall mapme`.

This installs the newest code, without the web interface. For the interface, use the app or
[build it yourself](../CONTRIBUTING.md#english).

## Check your first trace

Save the raw output of a model in a file. This works in bash, zsh and PowerShell:

```bash
echo '<think>16 × 15 = 250 euro.</think>The output costs 250 euro.' > output.txt
mapme analyse output.txt
```

```
output.txt: 1 stappen, 1 signalen
  stap 1: Berekening klopt niet: 16 × 15 = 250 (verwacht 240)
```

The command line answers in Dutch for now. This says: step 1, wrong calculation, expected 240. The JSON export below has
English messages.

MapMe reads `<think>` tags, Harmony (gpt-oss), and the JSON of Ollama and of servers with the OpenAI API.

## Use the result in Python

```bash
mapme convert output.txt analysis.json --format analysis
```

```python
import json

analysis = json.load(open("analysis.json", encoding="utf-8"))
for signal in analysis["signals"]:
    print(signal["step"], signal["message"])
# n1 Wrong calculation: 16 × 15 = 250 (expected 240)
```

All fields are described in [export.md](export.md).

## Check a folder, or run it in CI

```bash
mapme analyse traces/ --format csv --output signals.csv
mapme analyse traces/ --fail-on-signals
```

| Exit code | Meaning |
|---|---|
| 0 | Done. With `--fail-on-signals`: no signals. |
| 1 | No trace files found, a file could not be read, or the output could not be written. |
| 2 | Wrong arguments. |
| 3 | At least one signal, only with `--fail-on-signals`. |

A step for GitHub Actions, for a repository that has its traces in `traces/`:

```yaml
- uses: astral-sh/setup-uv@v10
- run: uvx --from git+https://github.com/stijnmollemans/mapme mapme analyse traces/ --fail-on-signals
```

**No signal does not mean that the reasoning is right.** MapMe checks calculations, comparisons of numbers and simple equations, and
whether the answer follows from the reasoning. A signal is a hint, not a verdict.

## Next

- [Export for code and AI](export.md)
- [Test and fine-tune a model](training.md)
- Local attribution graphs need a large extra (PyTorch):
  `uv tool install "mapme[internals] @ git+https://github.com/stijnmollemans/mapme"`
- `mapme --help` and `mapme analyse --help` list every option.
- Something unclear? [Open an issue](https://github.com/stijnmollemans/mapme/issues/new/choose).
