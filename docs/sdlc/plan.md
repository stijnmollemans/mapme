# Plan: MapMe versie 1
Gebaseerd op: spec.md (APPROVED, merge b41199f, met N3-aanscherping van 2026-12-20)

Elke stap is één PR, met tests, en verwijst naar de requirements uit `spec.md`.

## Stappen
- [x] 1. **Kern-skelet**: Python-package `mapme` (uv, ruff, pytest), Pydantic-datamodel `mapme.trace/1`
      (meta, prompt, thinking, answer, nodes, edges), JSON-schema, CI-workflow (lint + tests). *(§6, N7, N8)*
- [x] 2. **Parsers en import**: `<think>…</think>`, Harmony `analysis`-kanaal, Ollama-JSON, OpenAI-compatibel
      `reasoning(_content)`; golden traces per model als fixtures. *(F2, F3)*
- [x] 3. **Heuristische segmentatie**: stappen, types en relaties met tekenposities; eerste eval-set van
      handmatig gelabelde traces. *(F4, F5, N4)*
- [x] 4. **Samenvattingen per knoop**: heuristische samenvatting (eerste zin, ingekort) als standaard;
      optioneel lokaal model. Ruwe tekst wordt nergens standaard getoond of geëxporteerd. *(N3)*
- [x] 5. **Exporters**: JSON (round-trip), CSV, GraphML; ruwe tekst alleen met expliciete optie. *(F8, N2, N3)*
- [x] 6. **Adapters**: Ollama (`think`, streaming) en OpenAI-compatibel; externe server zichtbaar gemarkeerd. *(F1, F2, N1)*
- [x] 7. **Server**: FastAPI + Server-Sent Events, CLI `mapme serve`. *(§4)*
- [x] 8. **UI**: React + TypeScript + Vite + Cytoscape.js; graaf, detailpaneel, lijstweergave, NL/EN. *(F6, N5, N6)*
- [x] 9. **Annotaties, disclaimer, opt-in voor ruwe tekst** met waarschuwing. *(F7, F10, N3)*
- [x] 10. **Rapporten**: Markdown en PDF (fpdf2). *(F8)*
- [x] 11. **Desktop**: Tauri 2 met Python-sidecar; builds voor Windows (x64 + ARM64) en één ander OS. *(§4, acceptatie 4)*
- [x] 12. **Vergelijkingsweergave** van twee traces. *(F9, should have)*
- [x] 13. **Acceptatietest**: testverslag tegen §9 van de spec en de succescriteria van de intent (`acceptance-report.md`).

## Tests per stap
Unit-tests in `tests/` per module; golden-trace-tests vanaf stap 2; round-trip-test in stap 5;
Playwright-tests vanaf stap 8. Bugfixes: eerst falende test (zie `CLAUDE.md`).

## Risiconiveau per stap
- Exploratie: 12
- Routine: 1, 2, 3, 4, 7, 8, 10
- Kritiek: 5 en 9 (wat er met ruwe tekst en gebruikersdata gebeurt), 6 (netwerkverkeer naar servers), 11 (installers)
