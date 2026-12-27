# Bijdragen / Contributing

[Nederlands](#nederlands) · [English](#english)

## Nederlands

Fouten, vragen en voorstellen zijn welkom in de [issues](https://github.com/stijnmollemans/mapme/issues/new/choose).
Een kwetsbaarheid meldt u privé, zie [SECURITY.md](SECURITY.md). Iedereen houdt zich aan de [gedragscode](CODE_OF_CONDUCT.md).

### Voor u code schrijft

1. Open voor een nieuwe functie eerst een issue. MapMe bouwt geen functie zonder goedgekeurde spec
   (zie [docs/sdlc](docs/sdlc/README.md)).
2. Een kleine fout of een verbetering in de documentatie mag meteen als pull request.

### Opzetten en controleren

U hebt [uv](https://docs.astral.sh/uv/), Node.js 22 en Google Chrome nodig.

```bash
# Kern
uv sync
uv run ruff check .
uv run ruff format --check .
uv run pytest -q

# Webinterface
cd ui
npm ci
npm run typecheck
npm test
npm run build
npm run e2e
```

### Afspraken

- Eén onderwerp per pull request, met een verwijzing naar de issue of spec.
- Een bugfix begint met een commit met een falende test. Daarna volgt de fix, zonder die test te wijzigen.
- Commits volgen [Conventional Commits](https://www.conventionalcommits.org/) en zijn in het Engels, net als de code.
  Teksten voor gebruikers zijn in het Nederlands. De documentatie voor ontwikkelaars (`docs/*.md`) is in het Engels.
- Ruwe redeneertekst staat nooit standaard aan, niet op het scherm en niet in een export.
- Gebruik geen echte persoonsgegevens in tests, voorbeelden of schermafbeeldingen.
- [REVIEW.md](REVIEW.md) zegt waarop een pull request wordt nagekeken.

Uw bijdrage valt onder de licentie van het project, [GPL-3.0](LICENSE).

## English

Bug reports, questions and ideas are welcome in the [issues](https://github.com/stijnmollemans/mapme/issues/new/choose),
in English or Dutch. Report a vulnerability in private, see [SECURITY.md](SECURITY.md). Everyone follows the
[code of conduct](CODE_OF_CONDUCT.md).

1. For a new feature, open an issue first. MapMe does not build a feature without an approved spec
   (see [docs/sdlc](docs/sdlc/README.md), in Dutch).
2. A small bug or a documentation fix can go straight to a pull request.
3. Set up the project and run the checks. You need [uv](https://docs.astral.sh/uv/), Node.js 22 and Google Chrome.
   ```bash
   git clone https://github.com/stijnmollemans/mapme && cd mapme
   uv sync
   uv run ruff check . && uv run ruff format --check . && uv run pytest -q

   cd ui
   npm ci
   npm run typecheck && npm test && npm run build && npm run e2e
   cd ..

   uv run mapme serve            # your version, on http://127.0.0.1:8765
   ```
4. Keep to one subject per pull request and link the issue or spec.
5. Start a bug fix with a commit that adds a failing test. Then add the fix without changing that test.
6. Write code and [Conventional Commits](https://www.conventionalcommits.org/) in English. We can help with Dutch texts.
7. Never show or export raw reasoning text by default.
8. Do not use real personal data in tests, examples or screenshots.

Your contribution is licensed under [GPL-3.0](LICENSE), like the rest of the project.
