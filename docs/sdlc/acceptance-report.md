# Acceptatietestverslag MapMe v1

**Status:** CONCEPT. Het geautomatiseerde deel is groen; drie onderdelen wachten op een test door de product owner (zie §4).
**Datum:** 2026-12-20 · **Toetst:** `spec.md` §9 en de succescriteria van `intent.md` · **Plan:** stap 13

## 1. Samenvatting

| Criterium | Status | Bewijs |
|---|---|---|
| §9.1 F1–F8 en F10 met DeepSeek-R1, Qwen3, gpt-oss via Ollama en één OpenAI-compatibel model | 🟡 Deels | Alle formaten getest met opgenomen golden traces (§2). Een live run met echte modellen staat open (§4.1). F5 en F6 zijn niet volledig (§3). |
| §9.2 Succescriteria 1–4 aangetoond | 🟡 Deels | SC1, SC3 en SC4 zijn automatisch aangetoond. SC2 is een gebruikerstest (§4.2). |
| §9.3 JSON-export → import geeft een identieke graaf | ✅ | `test_json_export_reimports_as_identical_graph`. Tijdens deze test gevonden en hersteld (§5). |
| §9.4 Web- en desktopapp starten zonder internet (Windows + één ander OS) | 🟡 Deels | Linux: verpakte server start zonder netwerk (§2.3). Windows: test door de PO (§4.3). |

## 2. Geautomatiseerde tests

Alle tests draaien in CI (GitHub Actions: `CI` en `Desktop`) en lokaal.

| Suite | Resultaat |
|---|---|
| Kern: `ruff check`, `ruff format --check`, `pytest -q` | OK, 87 passed |
| UI: `typecheck`, Vitest, `build`, Playwright e2e (system-Chrome) | OK, 17 passed, e2e 2 passed |
| Desktop-installers (Windows x64, Windows ARM64, Linux x64, macOS ARM64) | OK in [Actions-run 50645400949](https://github.com/stijnmollemans/mapme/actions/runs/50645400949) |

### 2.1 `tests/test_acceptance.py`
- **Elke modelfamilie offline** (DeepSeek-R1, Qwen3, gpt-oss, Ollama-JSON, OpenAI-compatibel/vLLM). Voor elk formaat: importeren, disclaimer aanwezig (F10), en exporteren naar alle 5 formaten. Elke uitgaande netwerkverbinding laat de test falen (N1, SC4).
- **JSON round-trip** met annotatie en typecorrectie, met en zonder ruwe tekst (§9.3, SC3, F8).
- **Performance**: een trace van 5.040 woorden (meer dan 5.000 tokens) wordt in 0,015 s een graaf van 700 stappen. De norm is 10 s (N4, SC1).

### 2.2 Overige dekking
- Parsers en golden traces per model (`test_parsers.py`, 8 fixtures).
- Segmentatie-eval op handmatig gelabelde traces in NL, EN en ZH (`tests/eval/labelled.json`).
- Server: ruwe tekst pas na `confirm=true` (N3), extern alleen met `allow_remote` (N1), Host- en Origin-controle.
- UI: lijstweergave met toetsenbord (N5), NL/EN (N6), annoteren, ruwe tekst achter waarschuwing, vergelijken (F9).

### 2.3 Offline start van de verpakte server (Linux)
De PyInstaller-sidecar van de desktopapp is gestart in een netwerknamespace zonder internet, met alleen loopback. `/api/health` en de UI antwoordden; een verbinding naar internet faalde zoals verwacht. De Tauri-shell laadt alleen lokale inhoud, dus die heeft ook geen internet nodig.

## 3. Bevindingen per requirement

| ID | Status | Toelichting |
|---|---|---|
| F1, F2 | ✅ | Ollama- en OpenAI-adapters, gestreamd (SSE). Getest met opgenomen streams. |
| F3 | ✅ | Plakken van tekst, Ollama/OpenAI-JSON en nu ook MapMe-JSON. |
| F4 | ✅ met beperking | Heuristisch. Bekend gemis: "Maar wacht" en "een alternatieve lezing" worden in het Nederlands nog niet herkend als correctie of alternatief. De gebruiker kan het type corrigeren (F7). |
| F5 | 🟡 | *Volgt uit*, *corrigeert*, *alternatief voor* en *verwijst naar* worden automatisch gelegd. *Verwerpt* bestaat in het datamodel, maar wordt nog niet automatisch herkend. |
| F6 | 🟡 | Zoomen, klikken, samenvatting, type en relaties werken, en het spindiagram licht buren op. **Inklappen per fase is niet gebouwd.** De positie en het tokenaantal staan in het datamodel en de export. |
| F7, F8, F10 | ✅ | |
| F9 | ✅ | Vergelijkingsweergave (stap 12). |
| N1 | ✅ | Alleen 127.0.0.1, geen telemetrie, een externe server alleen na toestemming en dan zichtbaar gemarkeerd. |
| N2 | ✅ | Model, adapter en parameters staan in elke export, met disclaimer. |
| N3 | ✅ | Samenvattingen standaard; ruwe tekst alleen na opt-in, ook bij export. |
| N4 | ✅ | Zie §2.1. |
| N5 | ✅ | Lijstweergave volledig met toetsenbord. Een formele WCAG-audit is niet uitgevoerd. |
| N6, N7 | ✅ | NL/EN. Afhankelijkheden (MIT, Apache-2.0, LGPL) zijn compatibel met GPL-3.0. |
| N8 | ✅ | Geen pickle. Een MapMe-import wordt gevalideerd tegen het trace-schema. |

## 4. Open: test door de product owner

### 4.1 Live run met echte modellen (§9.1)
Op je eigen pc met [Ollama](https://ollama.com):
1. `ollama pull deepseek-r1:8b`, `ollama pull qwen3:8b`, `ollama pull gpt-oss:20b`.
2. Start MapMe (desktopapp of `uv run mapme serve`) en stel elk model dezelfde vraag via "Model draaien".
3. Controleer per model: de graaf verschijnt binnen 10 s na het antwoord, de stappen zijn zinnig, de export werkt.
4. Optioneel: één model via LM Studio of llama.cpp-server (OpenAI-compatibel).

### 4.2 Gebruikerstest SC2
Vijf vragen waarbij het model een fout maakt en zichzelf (niet) herstelt. Een testpersoon zoekt in de graaf, **zonder ruwe tekst**, de stap waar het ontspoort. Geslaagd als dat lukt bij minstens 4 van de 5. Noteer per vraag: gevonden ja/nee, tijd, opmerkingen.

### 4.3 Desktop op Windows zonder internet (§9.4)
Download de Windows-installer uit de Actions-run (§2). Zet wifi uit, installeer en start MapMe en importeer een trace. Let op: de installer is niet gesigneerd (PO-beslissing 2026-12-20), dus Windows toont een SmartScreen-waarschuwing.

## 5. Gevonden en hersteld tijdens deze test
- **Een MapMe-JSON-export kon niet terug worden ingelezen** in de app (alleen via code). Werkwijze volgens CLAUDE.md: eerst de falende test gecommit, daarna de fix. `/api/import` herkent nu `mapme.trace/1` en laadt de trace met annotaties en correcties.

## 6. Advies
Versie 1 is klaar voor de PO-tests van §4. Na een geslaagde §4 kan de status naar `APPROVED`. Kandidaten voor een volgende iteratie: inklappen per fase (F6), automatisch *verwerpt* (F5), betere NL-markers, en signeren van de installers.
