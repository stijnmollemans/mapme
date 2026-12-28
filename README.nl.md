# MapMe (MMai)

[![CI](https://github.com/stijnmollemans/mapme/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/stijnmollemans/mapme/actions/workflows/ci.yml)
[![CodeQL](https://github.com/stijnmollemans/mapme/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/stijnmollemans/mapme/actions/workflows/codeql.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)

[Website en demo](https://stijnmollemans.github.io/mapme/) · [English](README.md) · [Bijdragen / Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

MapMe is een debugger voor de redenering van open-weight AI-modellen, voor ontwikkelaars. Het zet de redeneertekst om in
een doorklikbaar diagram, rekent berekeningen na, en wijst stappen aan die een tweede blik verdienen. Het resultaat
exporteert u als JSON voor uw eigen code of voor een ander AI-model. Alles draait op uw computer.

![MapMe leest een redenering en wijst stap 3 aan: 16 × 15 = 250, verwacht 240](site/img/demo.gif)

## Snel beginnen

Met [uv](https://docs.astral.sh/uv/getting-started/installation/) en Git. U hebt geen model en geen kopie van de code nodig:
```bash
uv tool install git+https://github.com/stijnmollemans/mapme
echo '<think>16 × 15 = 250 euro.</think>De uitvoer kost 250 euro.' > uitvoer.txt
mapme analyse uitvoer.txt --lang nl
```
MapMe meldt dat de berekening niet klopt en dat 240 verwacht werd.

## Waarvoor

- **Een fout antwoord uitzoeken**: zie in welke stap het misging, en of het antwoord de eigen conclusie volgt.
- **Modeluitvoer controleren in een script of CI**: `mapme analyse` leest een hele map en geeft een afsluitcode.
- **Fouten zoeken in logica, code en feiten**: laat een redeneermodel op uw eigen computer meelezen. Dat is traag en het kan
  zich vergissen ([hoe goed het werkt, in het Engels](docs/getting-started.md)).
- **Een agent nakijken**: zie elke beurt met de toolaanroepen en resultaten, mislukte tools, herhaalde aanroepen, en welke
  cijfers in het antwoord uit een tool komen ([voorbeeld en formaten, in het Engels](docs/agents.md)).
- **Modellen of prompts vergelijken**: leg twee traces naast elkaar, of stel dezelfde vraag tot vijf keer.
- **Een stap aanpassen**: laat een lokaal model vanaf die stap verder redeneren en kijk of het antwoord verandert.
- **Een ander AI-model laten meelezen**: geef het de export, die zichzelf uitlegt.

## Status

**v0.3.0 (pre-release).** MapMe is automatisch getest, ook als geïnstalleerde app zonder internet op Windows en Linux.
Tests met gebruikers staan nog open (`docs/sdlc/acceptance-report.md`). Wat de versie kan, staat in [CHANGELOG.md](CHANGELOG.md).

## Installeren

- **Desktopapp**: download de installer voor uw systeem bij de [releases](../../releases).
  De installers hebben geen certificaat van Microsoft of Apple, dus beide tonen bij de eerste start een waarschuwing.
  Op Windows kiest u "Meer informatie" en dan "Toch uitvoeren". Op macOS kiest u "Open toch" in Systeeminstellingen,
  onder Privacy en beveiliging. Exports komen in uw map Downloads.
- **Opdrachtregel**: `uv tool install git+https://github.com/stijnmollemans/mapme`, bijwerken met `uv tool upgrade mapme`. Hierin zit de
  webinterface nog niet; gebruik daarvoor de desktopapp of bouw ze zelf.
- **Webapp (lokaal)**: zie *Ontwikkelen* hieronder. Daarna start `uv run mapme serve` MapMe op
  http://127.0.0.1:8765.
- Voor live runs hebt u [Ollama](https://ollama.com) nodig met een redeneermodel, bv. `ollama pull qwen3:8b`.

## Traces in bulk controleren

```bash
mapme analyse map-met-traces/ --format csv --lang nl --output signalen.csv
```
Dit controleert elke trace in de map op rekenfouten, herhaling en een antwoord dat niet bij de redenering past.
Alles gebeurt lokaal, zonder model, tenzij u er met `--check-model` een kiest. Met `--fail-on-signals` is de afsluitcode 3 als er signalen zijn, handig in scripts.
Geen signaal betekent niet dat alles klopt.

Een bestand mag veel redeneringen bevatten: één antwoord per regel (JSON Lines), een JSON-lijst of de batchuitvoer van OpenAI
en vLLM. MapMe controleert elke redenering apart en toont ze als `bestand.jsonl#3`. Wat niet leesbaar is, wordt gemeld, en
de afsluitcode is dan 1.

## Exporteren voor code en AI

```bash
mapme convert uitvoer.txt analyse.json --format analysis          # één trace
mapme analyse map-met-traces/ --format jsonl --output alles.jsonl  # één analyse per regel
mapme schema                                                       # het JSON Schema
```
In de app staat dat bestand onder Exporteren, als **JSON voor code en AI**. Velden, een voorbeeld in Python en
aandachtspunten staan in [docs/export.nl.md](docs/export.nl.md).

## Een model testen en bijtrainen

```bash
mapme test vragen.jsonl --model qwen3:1.7b --runs 5 --output ronde1 --include-raw
```
Dit stelt uw vragen aan een lokaal model, beoordeelt elke run en schrijft testresultaten en trainingsbestanden voor SFT, KTO en
DPO. Hoe u daarmee een model in rondes verbetert, en waar u op moet letten, staat in [docs/training.nl.md](docs/training.nl.md).

## Werkwijze

Dit project volgt het [AI-Native SDLC Playbook van Anthropic](https://claude.com/resources/articles/the-ai-native-sdlc-playbook).
Elke fase levert een geversioneerd artefact op dat de volgende fase start. De Git-historiek is het auditspoor.

| Fase | Artefact | Eigenaar van de beslissing |
|---|---|---|
| 1. Plan | `docs/sdlc/intent.md` | Product owner |
| 2. Design | `docs/sdlc/spec.md` | Product owner + policy owner (privacy/security) |
| 3. Build | `docs/sdlc/plan.md`, code, `CLAUDE.md`, `.claude/` | Engineer |
| 4. Test | failing-first tests, evals in CI | Engineer |
| 5. Deploy | PR + `REVIEW.md`, menselijke goedkeuring | Code owner |
| 6. Maintain | diagnose als nieuwe `intent.md` | Automatisch, mens beslist |

Zie [docs/sdlc/README.md](docs/sdlc/README.md) voor de volledige uitleg en de risiconiveaus.

## Structuur

```
CLAUDE.md              Instructies en conventies voor Claude Code
REVIEW.md              Reviewbeleid voor PR's (mens en Claude)
docs/sdlc/             SDLC-artefacten per fase + sjablonen
.claude/settings.json  Hooks en permissies (deterministische controles)
.claude/hooks/         Hook-scripts
.claude/skills/        Skills (o.a. /verify)
site/                  Website (statisch, NL/EN/FR), zie docs/sdlc/spec-site.md
src/  tests/  ui/  desktop/   Kern, tests, webinterface en desktopapp
```

## Ontwikkelen

```bash
uv sync                       # Python-kern
cd ui && npm ci && npm run build && cd ..   # UI bouwen naar src/mapme/ui
uv run mapme serve            # open http://127.0.0.1:8765
```
Tijdens UI-ontwikkeling: `uv run mapme serve` in één terminal en `npm run dev` in `ui/` (proxy naar de API).

## Bijdragen en beveiliging

Fouten en voorstellen zijn welkom, zie [CONTRIBUTING.md](CONTRIBUTING.md). Een kwetsbaarheid meldt u privé, zie
[SECURITY.md](SECURITY.md). MapMe valt onder de [GPL-3.0](LICENSE).
