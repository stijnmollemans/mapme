# CLAUDE.md

Kort houden. Voeg een regel toe zodra dezelfde fout twee keer gebeurt.

## Project
MapMe visualiseert de gedachtengang van open-weight AI-modellen (doorklikbaar, exporteerbaar).
Werkwijze: Anthropic AI-Native SDLC. Lees eerst `docs/sdlc/README.md`.

## Fasevolgorde (niet overslaan)
1. Geen `spec.md` zonder goedgekeurde `intent.md` (status `APPROVED` in de kop).
2. Geen code zonder goedgekeurde `spec.md`. Start bouwwerk in plan mode en schrijf `docs/sdlc/plan.md`.
3. Bugfix: eerst een falende test committen, daarna de fix. De test mag daarbij niet wijzigen.

## Klaar betekent
Draai `/verify` en meld het resultaat letterlijk. Meld nooit "klaar" zonder groene run.
- Kern (Python): `uv sync`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest -q`
- UI (in `ui/`): `npm ci`, `npm run typecheck`, `npm test`, `npm run build`, `npm run e2e` (system-Chrome, na build)

## Ruwe redeneertekst (spec N3)
Nooit standaard tonen of exporteren. Alleen achter een expliciete opt-in (`include_raw=True`, UI-knop met waarschuwing).

## Conventies
- Documentatie en gebruikersteksten in het Nederlands; code, identifiers en commits in het Engels.
- Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`).
- Eén onderwerp per PR; elke PR verwijst naar de intent of spec die ze uitvoert.
- Geen secrets of `.env`-bestanden lezen of committen.
- Privacy: modelinvoer en -uitvoer kunnen persoonsgegevens bevatten (GDPR). Standaard lokaal verwerken,
  niets naar externe diensten sturen zonder expliciete keuze van de gebruiker.

## Veelgemaakte fouten
(nog leeg)
