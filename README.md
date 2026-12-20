# MapMe (MMai)

MapMe maakt de gedachtengang van een AI-model visueel en doorklikbaar, zodat een gebruiker die kan bekijken,
interpreteren en exporteren voor verdere analyse. De focus ligt op **open-weight modellen**.

## Status

Fase 1 (Plan) van de AI-native SDLC: `docs/sdlc/intent.md` bevat de beslissingen van de product owner en wacht op formele goedkeuring
van de product owner. Er is nog geen code; de technische keuzes volgen in Fase 2 (Design).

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
src/  tests/           Code en tests (vanaf Fase 3)
```
