# Acceptatietestverslag MapMe fase 2 (attributiegrafen)

**Status:** CONCEPT. Het geautomatiseerde deel is groen, inclusief echte runs met Qwen3-0.6B in CI. De drie PO-tests zijn op 2026-12-22 **gesimuleerd** op een CI-runner (§6); ze vervangen de test door de product owner niet (§4).
**Datum:** 2026-12-21 · **Toetst:** `spec-fase2.md` §8 en de succescriteria van `intent-fase2.md` · **Plan:** `plan-fase2.md` stap 10

## 1. Samenvatting

| Criterium | Status | Bewijs |
|---|---|---|
| §8.1 G1, G4 en G8 met minstens 2 echte circuit-tracer-grafen, zonder torch | ✅ | 2 echte Qwen3-0.6B-grafen in `tests/fixtures/internals/real/`; `tests/test_internals_real_fixtures.py` en e2e `real-graph.spec.ts` (§2.2) |
| §8.2 G2 en G5 met Qwen3-0.6B op CPU in CI | ✅ | Workflow **Internals** (§2.3) |
| §8.2 Qwen3-1.7B volgens M2 op de pc van de PO | 🔴 Gesimuleerd: past niet in 16 GB zonder GPU | §6.1; PO-test §4.1 blijft open |
| §8.3 Succescriteria 1–5 uit `intent-fase2.md` | 🟡 Deels | SC2, SC3 en SC5 aangetoond; SC4 gesimuleerd 5/5 met 0.6B, SC1 gesimuleerd niet gehaald (§3, §6) |
| §8.4 Een `.pt`-bestand wordt geweigerd | ✅ | `test_malicious_pickle_is_refused_and_never_executed` en e2e (§2.1) |

## 2. Geautomatiseerde tests

| Suite | Resultaat |
|---|---|
| Kern: `ruff check`, `ruff format --check`, `pytest -q` | OK, 198 passed, 5 skipped (echte runs, alleen in Internals) |
| UI: `typecheck`, Vitest, `build`, Playwright e2e (system-Chrome) | OK, 35 passed, e2e 9 passed |
| Internals (GitHub Actions, CPU, Qwen3-0.6B) | OK, 24 passed in 8 min |

### 2.1 Security en privacy
- **M3:** `.pt`, `.pth`, `.pkl`, `.pickle`, `.bin`, `.ckpt` en `.npy` worden op naam geweigerd. Pickle, torch-zip en numpy worden op de eerste bytes geweigerd, vóór er iets geparsed wordt.
  - Een kwaadaardige pickle (`os.system`) wordt geweigerd via de functie en via het endpoint, en het markeerbestand ontstaat nooit.
  - Bij lokaal rekenen moet een modelrepository `.safetensors` aanbieden. MapMe schrijft of leest nooit een `.pt`.
- **N3:** grafen die aan een trace gekoppeld zijn, tonen en exporteren standaard geen tokentekst. Bij stapinvloed komt de ruwe redenering nooit in de UI (test).
- **M4/G7:**
  - Downloaden vraagt per model een akkoord, met grootte en licenties.
  - Neuronpedia-labels vragen apart toestemming. Er gaan alleen het model-id, de laag en het featurenummer naar buiten (test).
  - Het modellenoverzicht doet geen netwerkverkeer (test).

### 2.2 Echte grafen (§8.1)
Berekend in CI met `Qwen/Qwen3-0.6B` en `mwhanna/qwen3-0.6b-transcoders-lowl0`, gesnoeid met 0.8/0.98.

| Graaf | Knopen / verbindingen | Doel (kans) | Niet verklaard (M5) |
|---|---|---|---|
| The capital of Belgium is | 219 / 8.522 | " Brussels" (91%) | 33% |
| De hoofdstad van België is | 205 / 8.905 | " een" (10%) | 39% |

Beide grafen worden ingelezen, ongewijzigd teruggeschreven, als GraphML gelezen door networkx, en in de UI binnen 10 s getoond, met drempelschuif en tabel. Er is geen torch voor nodig (test).

### 2.3 Lokaal rekenen en stapinvloed (§8.2)
Gemeten op een GitHub-runner (4 vCPU, 16 GB, geen GPU):

| Run | Duur |
|---|---|
| Eerste graaf, inclusief download van model en transcoders | 164 s |
| Graaf voor een NL-prompt (model al geladen) | 51–75 s |
| Stapinvloed voor stap 3 van een trace met 3 stappen | 190 s |

Uitkomst van de stapinvloed in CI: vraag 38%, stap 1 21%, stap 2 19%.
- Stap 1 krijgt de vlag "intern sterk, niet in de tekst".
- De tekstrelatie met stap 2 heeft wel interne steun.

## 3. Succescriteria `intent-fase2.md`

| SC | Status | Toelichting |
|---|---|---|
| 1. Qwen3-1.7B, ≤ 64 tokens: < 5 min zonder GPU, < 1 min met GPU van 16 GB | 🔴 gesimuleerd | Qwen3-0.6B haalt de norm ruim (§2.3). Qwen3-1.7B loopt op 16 GB zonder GPU uit het geheugen, met beide backends van circuit-tracer (§6.1). Met GPU niet getest. |
| 2. Elders gemaakte JSON inlezen en tonen zonder model of GPU | ✅ | §2.2, en de live demo met voorbeeldgrafen |
| 3. Model, transcoders, niet-verklaard deel en aangepaste disclaimer bij elke graaf | ✅ | UI, GraphML, CSV, Markdown en PDF (tests in `test_internals_export.py`) |
| 4. Voor minstens 3 van 5 testvragen een zinvolle koppeling stap ↔ features | ✅ | Oordeel van de PO (2026-12-22): 4 van 5 met Qwen3-0.6B op zijn laptop. De afgekeurde vraag leidde tot fase 6 (`acceptance-report-fase6.md`). |
| 5. Zonder uitbreiding werkt v1 ongewijzigd, ook offline | ✅ | Alle v1-tests groen. Torch zit niet in de basisinstallatie (test). De UI toont de installatie-instructie. |

## 4. Open: tests door de product owner
1. **Qwen3-1.7B op je eigen pc (SC1, M2).**
   - Installeer met `pip install "mapme[internals]"`.
   - Kies in de tab Intern "Qwen3 1.7B" en een vraag van hoogstens 64 tokens.
   - Meet de tijd, eerst zonder GPU en daarna met GPU als je die hebt.
2. **Vijf testvragen (SC4).**
   - Lees vijf traces in, bijvoorbeeld de btw-voorbeelden.
   - Bereken per trace de interne invloed van een conclusiestap.
   - Beoordeel of de tabel en de vlaggen zinvol zijn.
3. **Neuronpedia-labels (G7)** met Qwen3-4B: controleer of de labels verschijnen in de UI. Koppeling en JSON-veld zijn intussen live nagekeken (§6.3).

## 5. Bevindingen en beperkingen
- **Kleine modellen in het Nederlands.** Qwen3-0.6B voorspelt bij de Nederlandse vraag " een" (10%) in plaats van " Brussel". In het Engels is dat " Brussels" (91%). Voor Nederlandse vragen is 1.7B of groter aan te raden.
- **Niet-verklaard deel.** Bij echte grafen is 33–39% van het randgewicht niet verklaard door de transcoders. MapMe toont dat bij elke graaf (M5).
- **Layout.** In echte grafen zitten de meeste features op de laatste tokenpositie, waardoor die kolom breed wordt. Inzoomen werkt; een compactere layout is een mogelijke verbetering.
- **Stap 9 (eigen GPU-server, G9)** is uitgesteld. Die stap is optioneel en vraagt een beslissing over hoe een MapMe-server buiten localhost veilig bereikbaar wordt.
- **Labels.** Er is alleen een koppeling met Neuronpedia voor Qwen3-4B. Voor andere modellen meldt MapMe dat er nog geen labels zijn.

## 6. Gesimuleerde PO-tests (2026-12-22)
**GESIMULEERD.** Uitgevoerd met de workflow **PO simulation** (`.github/workflows/po-simulation.yml`, alleen op verzoek) op een GitHub-runner: 4 vCPU, 16 GB RAM, 3 GB swap, geen GPU. Resultaten staan als `MAPME-SIM`-regels in de joblogs. Dit is geen pc van de PO en geen gebruikerstest.

### 6.1 SC1: Qwen3-1.7B zonder GPU
| Poging | Resultaat |
|---|---|
| float32 (standaard van circuit-tracer) | Runner valt weg tijdens het laden |
| bfloat16, backend transformerlens | Piek 14,7 GB bij het omzetten van het model; gestopt |
| bfloat16, backend nnsight | 10,6 GB na het laden; runner valt weg bij het rekenen |

Gevonden en opgelost (elk eerst met een falende test):
- **#41** Modellen laadden in float32, terwijl de geheugenschatting van bfloat16 uitging. Nu bfloat16, behalve Qwen3-0.6B.
- **#49** De batch van 512 backward passes liet ook Qwen3-0.6B bij ~50 tokens tot 15 GB oplopen. De batch krimpt nu met de tekstlengte; de piek is 5,6–6,8 GB.

Conclusie: met circuit-tracer 0.5.5 past Qwen3-1.7B niet in 16 GB zonder GPU. De schatting in de modellijst (10,5 GB) is dus te laag. Aanbeveling: 1.7B op een pc met ≥ 32 GB of een GPU, of via import (G1).

### 6.2 SC4: vijf testvragen
Model Qwen3-0.6B, 3–4,5 min per vraag. Elke trace heeft een vraag, vier stappen en één afleider die niets met het antwoord te maken heeft. Uitgelegd wordt het laatste token van de conclusie. Aandeel van de interne invloed:

| Vraag | Doel (kans) | Vraag | Stap 1 | Afleider | Stap 3 | Niet verklaard |
|---|---|---|---|---|---|---|
| Hoofdstad van België | "el" van Brussel (99,8%) | 22% | 9% | 6% | **21%** ¹ | 29% |
| Btw op brood | "6" (39%) | 33% | **12%** ¹ | 8% | **34%** ¹ | 44% |
| Twee dozen eieren | "4" van 24 (13%) | 44% | **13%** ¹ | 9% | **19%** ¹ | 51% |
| Btw op een boek (met correctie) | "6" (15%) | 36% | 31% ² | 4% | **19%** ¹ | 39% |
| Eiffel Tower (EN) | " France" (12%) | 39% | **32%** ¹ | 5% | **10%** ¹ | 33% |

¹ stap waar de conclusie in de tekst op steunt. ² verworpen aanname (21%), vlag "intern sterk, niet in de tekst". De rest tot 100% is de conclusiestap zelf.

Oordeel (Claude, niet de PO):
- In alle vijf vragen krijgt de afleider het kleinste aandeel (4–9%), en krijgen de stappen waar de tekst op steunt meer. Dat is 5 van 5, de norm is 3 van 5.
- De vraag zelf weegt telkens zwaar (22–44%). Dat is te verwachten.
- Bij de correctie weegt de verworpen aanname "21 procent" intern nog 31%. MapMe markeert dat. Dat is precies het soort signaal waar de vlag voor bedoeld is.
- Beperkingen: klein model, korte zelfgeschreven redeneringen, lage kans op het doeltoken bij 4 van 5 vragen, en tot 51% niet verklaard.

### 6.3 Neuronpedia-labels voor Qwen3-4B
- Opgevraagd: 20 features (lagen 0, 8, 16, 24 en 32, index 0–3). Alleen model-id, laag en featurenummer gingen naar buiten (M4).
- 16 van 20 kregen een label, bijvoorbeeld "magnitude or importance" (laag 8) en "Musicians" (laag 8).
- De koppeling `qwen3-4b/{laag}-transcoder-hp` en het veld `explanations[].description` kloppen.
- Niet getest: labels in de UI bij een echte 4B-graaf, want 4B past niet op de runner.
