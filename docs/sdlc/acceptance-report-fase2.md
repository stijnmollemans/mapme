# Acceptatietestverslag MapMe fase 2 (attributiegrafen)

**Status:** CONCEPT. Het geautomatiseerde deel is groen, inclusief echte runs met Qwen3-0.6B in CI. Drie onderdelen wachten op een test door de product owner (§4).
**Datum:** 2026-12-21 · **Toetst:** `spec-fase2.md` §8 en de succescriteria van `intent-fase2.md` · **Plan:** `plan-fase2.md` stap 10

## 1. Samenvatting

| Criterium | Status | Bewijs |
|---|---|---|
| §8.1 G1, G4 en G8 met minstens 2 echte circuit-tracer-grafen, zonder torch | ✅ | 2 echte Qwen3-0.6B-grafen in `tests/fixtures/internals/real/`; `tests/test_internals_real_fixtures.py` en e2e `real-graph.spec.ts` (§2.2) |
| §8.2 G2 en G5 met Qwen3-0.6B op CPU in CI | ✅ | Workflow **Internals** (§2.3) |
| §8.2 Qwen3-1.7B volgens M2 op de pc van de PO | 🟡 Open | PO-test §4.1 |
| §8.3 Succescriteria 1–5 uit `intent-fase2.md` | 🟡 Deels | SC2, SC3 en SC5 aangetoond; SC1 en SC4 zijn PO-tests (§3) |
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
| 1. Qwen3-1.7B, ≤ 64 tokens: < 5 min zonder GPU, < 1 min met GPU van 16 GB | 🟡 | Qwen3-0.6B haalt de norm ruim op een CI-runner (§2.3). 1.7B op een laptop is PO-test §4.1. |
| 2. Elders gemaakte JSON inlezen en tonen zonder model of GPU | ✅ | §2.2, en de live demo met voorbeeldgrafen |
| 3. Model, transcoders, niet-verklaard deel en aangepaste disclaimer bij elke graaf | ✅ | UI, GraphML, CSV, Markdown en PDF (tests in `test_internals_export.py`) |
| 4. Voor minstens 3 van 5 testvragen een zinvolle koppeling stap ↔ features | 🟡 | De techniek werkt (§2.3). Het oordeel "zinvol" is een gebruikerstest, PO-test §4.2. |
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
3. **Neuronpedia-labels (G7)** met Qwen3-4B: controleer of de labels verschijnen. Het JSON-veld kon vanuit de ontwikkelomgeving niet live worden nagekeken.

## 5. Bevindingen en beperkingen
- **Kleine modellen in het Nederlands.** Qwen3-0.6B voorspelt bij de Nederlandse vraag " een" (10%) in plaats van " Brussel". In het Engels is dat " Brussels" (91%). Voor Nederlandse vragen is 1.7B of groter aan te raden.
- **Niet-verklaard deel.** Bij echte grafen is 33–39% van het randgewicht niet verklaard door de transcoders. MapMe toont dat bij elke graaf (M5).
- **Layout.** In echte grafen zitten de meeste features op de laatste tokenpositie, waardoor die kolom breed wordt. Inzoomen werkt; een compactere layout is een mogelijke verbetering.
- **Stap 9 (eigen GPU-server, G9)** is uitgesteld. Die stap is optioneel en vraagt een beslissing over hoe een MapMe-server buiten localhost veilig bereikbaar wordt.
- **Labels.** Er is alleen een koppeling met Neuronpedia voor Qwen3-4B. Voor andere modellen meldt MapMe dat er nog geen labels zijn.
