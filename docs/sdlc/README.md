# AI-native SDLC voor MapMe

Gebaseerd op *The AI-Native SDLC Playbook* (Anthropic Applied AI, 2026). Kernidee: code schrijven is niet langer
de flessenhals; plannen, reviewen, testen en governance wel. Daarom start elk geversioneerd artefact de volgende
fase, en verschuift menselijke aandacht naar het beoordelen van die artefacten.

## De lus
```
intent.md ──► spec.md ──► plan.md ──► code + tests ──► PR (REVIEW.md) ──► release ──► monitoring
    ▲                                                                                   │
    └──────────────────────── diagnose als nieuwe intent.md ◄───────────────────────────┘
```

## Fasen
1. **Plan**: de opdrachtgever beschrijft in eigen woorden het probleem, de beperkingen en succescriteria in
   `intent.md`. Claude helpt aanscherpen. De product owner keurt goed (status `APPROVED` + merge).
2. **Design**: Claude schrijft requirements en ontwerp samen in `spec.md`, binnen de security-, privacy- en
   UX-kaders. Open punten worden met de policy owner opgelost vóór overdracht.
3. **Build**: start in plan mode, `spec.md` wordt `plan.md`. `CLAUDE.md` bevat conventies; skills in
   `.claude/skills/` geven richting; hooks in `.claude/settings.json` dwingen af. Parallel werk via git worktrees.
4. **Test**: elke sessie kan zichzelf verifiëren (`/verify`) vóór menselijke review. Bugfix = eerst falende test.
   Evals draaien in CI zodra `CLAUDE.md`, skills of hooks wijzigen.
5. **Deploy**: PR-review volgens `REVIEW.md`. Alleen een menselijke code owner keurt goed. De agent mag tot aan
   de productiepoort, niet erdoorheen.
6. **Maintain**: monitoring signaleert afwijkingen; een diagnose wordt een nieuwe `intent.md` en gaat terug de lus in.

## Risiconiveaus
Exploratie, routine, kritiek: zie `REVIEW.md`. Het niveau bepaalt hoeveel menselijke review een wijziging krijgt.

## Volwassenheid (crawl, walk, run)
- **Crawl** (nu): mensen prompten, Claude voert uit, mensen reviewen alles.
- **Walk**: Claude stelt voor en voert uit, mensen keuren artefacten goed.
- **Run**: mensen zetten grenzen en beleid; agents werken autonoom binnen die grenzen.

## Statistieken (af te spreken in Fase 2)
Eén snelheidsmetriek (bv. doorlooptijd intent → merge) en één kwaliteitsmetriek (bv. regressies per release).

## Sjablonen
`templates/intent.md`, `templates/spec.md`, `templates/plan.md`.
