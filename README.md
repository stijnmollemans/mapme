# MapMe

[![CI](https://github.com/stijnmollemans/mapme/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/stijnmollemans/mapme/actions/workflows/ci.yml)
[![CodeQL](https://github.com/stijnmollemans/mapme/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/stijnmollemans/mapme/actions/workflows/codeql.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](https://github.com/stijnmollemans/mapme/blob/main/LICENSE)

**Find the step where a model's reasoning goes wrong.**

MapMe is a debugger for the reasoning of open-weight AI models. It turns the reasoning text into a diagram you can click
through, recalculates every sum it finds, and points at the steps that deserve a second look. Everything runs on your
own computer.

![MapMe reads a reasoning trace and marks step 3: 16 × 15 = 250, expected 240](https://raw.githubusercontent.com/stijnmollemans/mapme/main/site/img/demo.gif)

[Website and live demo](https://stijnmollemans.github.io/mapme/) · [Nederlands](https://github.com/stijnmollemans/mapme/blob/main/README.nl.md) · [Contributing](https://github.com/stijnmollemans/mapme/blob/main/CONTRIBUTING.md) · [Security](https://github.com/stijnmollemans/mapme/blob/main/SECURITY.md)

## Quick start

With [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. You need no model and no copy of the code:

```bash
uv tool install git+https://github.com/stijnmollemans/mapme
echo '<think>16 × 15 = 250 euro.</think>The output costs 250 euro.' > output.txt
mapme analyse output.txt
```

MapMe reports that the calculation is wrong and that 240 was expected. The app is in English, Dutch and French. The command line
answers in English, or in Dutch with `--lang nl`.
Next: [Getting started](https://github.com/stijnmollemans/mapme/blob/main/docs/getting-started.md), with an example in Python and for CI.

## What you can do with it

- **Trace a wrong answer**: see in which step it went wrong, and whether the answer follows the model's own conclusion.
- **Check model output in a script or in CI**: `mapme analyse` reads a whole folder and returns an exit code.
- **Look for mistakes in logic, code and facts**: let a reasoning model on your own computer read along. It is slow and can be
  wrong ([how well it works](https://github.com/stijnmollemans/mapme/blob/main/docs/getting-started.md)).
- **Debug an agent**: see each turn with its tool calls and results, failed tools, repeated calls, and which figures in the
  answer came from a tool ([example and formats](https://github.com/stijnmollemans/mapme/blob/main/docs/agents.md)).
- **Compare models or prompts**: put two traces side by side, or ask the same question up to five times.
- **Change a step**: let a local model continue from there and see whether the answer changes.
- **Hand it to another AI model**: the JSON export explains itself.

It reads `<think>` tags, Harmony (gpt-oss), and the JSON of Ollama and of servers with the OpenAI API. Conversations
with tool calls can be in the form of OpenAI, Ollama, Anthropic or gpt-oss.

## Install

- **Desktop app**: installers for Windows, macOS and Linux are on the
  [releases page](https://github.com/stijnmollemans/mapme/releases). They have no Microsoft or Apple certificate, so both
  systems warn at the first start. On Windows choose "More info" and then "Run anyway". On macOS choose "Open Anyway" in
  System Settings, under Privacy & Security.
- **Command line**: `uv tool install git+https://github.com/stijnmollemans/mapme`, update with `uv tool upgrade mapme`. This has no
  web interface yet; use the desktop app for that, or build it.
- **Web app on your own computer** (needs Node.js 22 to build the interface):

  ```bash
  git clone https://github.com/stijnmollemans/mapme && cd mapme
  cd ui && npm ci && npm run build && cd ..
  uv run mapme serve            # open http://127.0.0.1:8765
  ```
- To put questions to a model you need [Ollama](https://ollama.com) with a reasoning model, for example
  `ollama pull qwen3:8b`. Pasting output works without it.

## Check traces in bulk

```bash
mapme analyse folder-with-traces/ --format csv --output signals.csv
```

This checks every trace for calculation errors, repetition and an answer that does not match the reasoning. With
`--fail-on-signals` the exit code is 3 when there is a signal. No signal does not mean that everything is right.

A file may hold many runs: one response per line (JSON Lines), a JSON list, or the batch output of OpenAI and vLLM. Each run
is checked on its own and shown as `file.jsonl#3`. A run that cannot be read is reported, and the exit code is then 1.

## Export for code and AI

```bash
mapme convert output.txt analysis.json --format analysis           # one trace
mapme analyse folder-with-traces/ --format jsonl --output all.jsonl # one analysis per line
mapme schema                                                        # the JSON Schema
```

Fields and an example in Python: [docs/export.md](https://github.com/stijnmollemans/mapme/blob/main/docs/export.md).

## Test and fine-tune a model

```bash
mapme test questions.jsonl --model qwen3:1.7b --runs 5 --output round1 --include-raw
```

This asks a local model your questions, grades each run, and writes test results and training files for SFT, KTO and DPO.
How to improve a model in rounds: [docs/training.md](https://github.com/stijnmollemans/mapme/blob/main/docs/training.md).

## Status

**v0.3.0, a pre-release.** MapMe is tested automatically, also as an installed app without internet on Windows and Linux.
It has not been tested with users yet. If you try it, an [issue](https://github.com/stijnmollemans/mapme/issues) about
what was unclear helps a lot. What this version does is in the [changelog](https://github.com/stijnmollemans/mapme/blob/main/CHANGELOG.md) (in Dutch).

The reasoning text is output of the model. It does not prove how the model really got to its answer.

## Contributing

Bug reports and ideas are welcome in English or Dutch, see [CONTRIBUTING.md](https://github.com/stijnmollemans/mapme/blob/main/CONTRIBUTING.md). Report a vulnerability in
private, see [SECURITY.md](https://github.com/stijnmollemans/mapme/blob/main/SECURITY.md). How the project is run: [docs/sdlc](https://github.com/stijnmollemans/mapme/blob/main/docs/sdlc/README.md) (in Dutch).

MapMe is licensed under the [GPL-3.0](https://github.com/stijnmollemans/mapme/blob/main/LICENSE).
