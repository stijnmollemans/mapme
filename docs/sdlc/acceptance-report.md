# Acceptatietestverslag MapMe v1

**Status:** CONCEPT. Het geautomatiseerde deel is groen, inclusief 5 scenariotests (§7). Drie onderdelen wachten op een test door de product owner (zie §4).
**Datum:** 2026-12-20 · **Toetst:** `spec.md` §9 en de succescriteria van `intent.md` · **Plan:** stap 13

## 1. Samenvatting

| Criterium | Status | Bewijs |
|---|---|---|
| §9.1 F1–F8 en F10 met DeepSeek-R1, Qwen3, gpt-oss via Ollama en één OpenAI-compatibel model | 🟡 Deels | Alle formaten getest met opgenomen golden traces (§2) en 5 scenario's (§7). Een live run met echte modellen staat open (§4.1). |
| §9.2 Succescriteria 1–4 aangetoond | 🟡 Deels | SC1, SC3 en SC4 zijn automatisch aangetoond. SC2 is een gebruikerstest (§4.2). |
| §9.3 JSON-export → import geeft een identieke graaf | ✅ | `test_json_export_reimports_as_identical_graph`. Tijdens deze test gevonden en hersteld (§5). |
| §9.4 Web- en desktopapp starten zonder internet (Windows + één ander OS) | ✅ | De geïnstalleerde app op Windows en Linux, automatisch getest zonder internet (§9). |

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
| F4 | ✅ | Heuristisch, in NL, EN en ZH. De NL-markers ("Maar wacht", "een alternatieve lezing", "kortom") zijn toegevoegd in PR 18. De gebruiker kan het type corrigeren (F7). |
| F5 | ✅ | Alle vijf de relaties worden automatisch gelegd. *Verwerpt* is toegevoegd in PR 19. |
| F6 | ✅ | Zoomen, klikken, samenvatting, type en relaties werken. Het spindiagram licht buren op. Inklappen per fase is toegevoegd in PR 20: een correctie of zijspoor begint een nieuwe fase. |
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
Sinds 2026-12-22 automatisch getest (§9), dus niet meer nodig voor §9.4. Zelf proberen kan zo: download de Windows-installer uit de Actions-run (§2). Zet wifi uit, installeer en start MapMe en importeer een trace. Let op: de installer is niet gesigneerd (PO-beslissing 2026-12-20), dus Windows toont een SmartScreen-waarschuwing.

## 5. Gevonden en hersteld tijdens deze test
- **Een MapMe-JSON-export kon niet terug worden ingelezen** in de app (alleen via code). Werkwijze volgens CLAUDE.md: eerst de falende test gecommit, daarna de fix. `/api/import` herkent nu `mapme.trace/1` en laadt de trace met annotaties en correcties.

## 6. Advies
Versie 1 is klaar voor de PO-tests van §4. Na een geslaagde §4 kan de status naar `APPROVED`. De punten uit §3 zijn intussen opgelost (PR 18–20). Het signeren van de installers blijft voorlopig overgeslagen (PO-beslissing).

## 7. Scenariotests (2026-12-20, op vraag van de PO)
Vijf uiteenlopende, complexe tests in `tests/test_scenarios.py`, plus een UI-test op schaal in `ui/e2e/long-trace.spec.ts`. Alleen het netwerk is nagebootst; de rest draait door de echte server.

| # | Scenario | Wat getoetst wordt | Resultaat |
|---|---|---|---|
| 1 | **Nederlands btw-vraagstuk** (intracommunautaire levering, art. 39bis), gestreamd via Ollama (Qwen3) | Verliesloze stream, alle staptypen, alle vijf de relaties, annotatie, 5 exports, JSON-herimport | ✅ na fix A |
| 2 | **gpt-oss Harmony** met toolcall en een geheime systeeminstructie in de redenering | Ruwe tekst lekt in geen enkele export zonder opt-in (N3); met opt-in wel; raw-endpoint vraagt bevestiging | ✅ |
| 3 | **Chinese redenering (Qwen3) via een externe OpenAI-compatibele server** | Zonder toestemming weigert de server (er wordt niets verstuurd). Met toestemming staat de vlag "extern" in exports en wordt de API-sleutel nooit opgeslagen | ✅ na fix B |
| 4 | **Vijandige en afgebroken invoer**: script-tags, CSV-formules, Mermaid- en codeblok-tekens, 4.000 woorden zonder punt, `<think>` zonder sluittag, ongeldige JSON | CSV-formules geneutraliseerd, niets breekt uit codeblokken, geldige GraphML/PDF, nette 422 bij ongeldige export | ✅ |
| 5 | **Schaal**: 24.000 woorden en 3.000 stappen via Ollama | Run en graaf in 5,8 s (norm 10 s), alle exports, herimport identiek. In de UI: 300 stappen in 0,9 s, 3.000 stappen in 4,4 s | ✅ na fix C |

**Gevonden en hersteld** (telkens eerst de falende test, daarna de fix):
- **A.** Samenvattingen stopten bij afkortingen: "vrijstelling art." in plaats van "art. 39bis".
- **B.** Chinese controle- en verwerpmarkers (验证, 这不行) splitsten een alinea niet in stappen.
- **C.** Een lange trace kreeg honderden faseknoppen (1.289 bij 3.000 stappen). Nu staan er maximaal 12, en de rest verschijnt op verzoek.

## 8. Live run met echte modellen in CI (2026-12-22)
De workflow **Live models** draait DeepSeek-R1 1.5B en Qwen3 1.7B via Ollama door de echte MapMe-server, met 4 vragen per
model. Alle 8 runs leveren een graaf op; JSON- en PDF-export duren samen minder dan 0,2 s. Dit dekt een deel
van §4.1. De grotere modellen, waaronder gpt-oss:20b, blijven een test op de pc van de product owner.

Correctie op §3: F6 stond op ✅, maar de plaats in de trace en het tokenaantal ontbraken in het detailpaneel. Beide zijn
toegevoegd (`spec-fase3.md`, H7); het tokenaantal is een schatting.

## 9. Desktopapp en schermlezer (2026-12-22)
De workflow **Desktop** installeert na elke bouw de installers zoals een gebruiker dat doet en bedient de app met
`desktop/smoke/smoke.mjs`: starten, het voorbeeld openen, alle zes de exports bewaren en nakijken, een trace plakken, en
controleren dat de Python-kern mee stopt. Een link openen in de browser is alleen op Linux getest.

| Systeem | Installer | Internet voor de app | Bediend |
|---|---|---|---|
| Windows x64 en ARM64 | `setup.exe` en `.msi` | geblokkeerd met de firewall | De geïnstalleerde app start; de rest met een bouw van dezelfde code met een testhaak |
| Linux x64 | `.deb` en `.AppImage` | netwerknaamruimte zonder internet | De geïnstalleerde app zelf |
| macOS (Apple silicon) | `.dmg`, alleen het zegel nagekeken | aanwezig | Een bouw van dezelfde code met een testhaak |

De waarschuwingen van Windows en macOS bij de eerste start, en de weergave op een echte pc, zijn niet getest.

De workflow **Screen reader** bedient de interface in Chrome met NVDA op Windows en controleert wat die zegt. Andere
schermlezers zijn niet getest, en een blinde gebruiker heeft MapMe nog niet geprobeerd.

**Gevonden en hersteld** (eerst de falende test):
- Links in de desktopapp openden nergens. Een script van `tauri-plugin-shell` ving de klik op.
- Op Linux zonder ingestelde gebruikersmappen werd geen export bewaard.
- De bouwtools van de AppImage zouden mee op de releasepagina gekomen zijn.
- Op macOS en Linux zei de app niet waar een export stond.
- NVDA las bij elke stap het hele detailpaneel voor, door elkaar. Nu leest ze alleen de gekozen stap.
- Bij het diagram stond voor een schermlezer geen verwijzing naar de lijst met dezelfde stappen.
