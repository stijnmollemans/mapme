# MapMe (MMai)

[![CI](https://github.com/stijnmollemans/mapme/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/stijnmollemans/mapme/actions/workflows/ci.yml)
[![CodeQL](https://github.com/stijnmollemans/mapme/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/stijnmollemans/mapme/actions/workflows/codeql.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)

[Website en demo](https://stijnmollemans.github.io/mapme/) · [Bijdragen / Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

MapMe maakt de gedachtengang van een AI-model visueel en doorklikbaar, zodat een gebruiker die kan bekijken,
interpreteren en exporteren voor verdere analyse. De focus ligt op **open-weight modellen**.

## Status

**v0.1.0 (pre-release).** Versie 1 uit `docs/sdlc/spec.md` is gebouwd en automatisch getest. De
acceptatietests door de product owner staan nog open (`docs/sdlc/acceptance-report.md`).
Wijzigingen per versie staan in [CHANGELOG.md](CHANGELOG.md).

## Installeren

- **Desktopapp**: download de installer voor jouw systeem bij de [releases](../../releases).
  De installers zijn niet gesigneerd, dus Windows en macOS tonen bij de eerste start een waarschuwing.
- **Webapp (lokaal)**: zie *Ontwikkelen* hieronder. Daarna start `uv run mapme serve` MapMe op
  http://127.0.0.1:8765.
- Voor live runs heb je [Ollama](https://ollama.com) nodig met een redeneermodel, bv. `ollama pull qwen3:8b`.

## Traces in bulk controleren

```bash
uv run mapme analyse map-met-traces/ --format csv --output signalen.csv
```
Dit controleert elke trace in de map op rekenfouten, herhaling en een antwoord dat niet bij de redenering past.
Alles gebeurt lokaal, zonder model. Met `--fail-on-signals` is de afsluitcode 3 als er signalen zijn, handig in scripts.
Geen signaal betekent niet dat alles klopt.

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
