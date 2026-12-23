# Spec: MapMe versie 1
Status: APPROVED (PR #2 gemerged door de product owner, 2026-12-20) · Gebaseerd op: intent.md (APPROVED, merge c72bb70) · Datum: 2026-12-20 · Product owner: Stijn

## 1. Doel van versie 1
Een open-source tool die de **redeneertekst** van open-weight modellen omzet in een **doorklikbare graaf**,
lokaal draait als webapp en als desktopapp, en de graaf exporteert naar JSON, CSV, GraphML, Markdown en PDF.
Modelinterne analyse (attributiegrafen) is Fase 2 en valt buiten deze spec, maar de architectuur laat er ruimte voor.

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| F1 | De gebruiker kiest een model via een **backend-adapter** (zie §4) en stelt een vraag. |
| F2 | MapMe vangt de redeneertekst (`thinking`) en het antwoord (`content`) gescheiden op, ook gestreamd. |
| F3 | MapMe kan ook een **bestaande trace importeren** (geplakte tekst, JSON, of een export van Ollama/OpenAI-compatibele API) zonder het model opnieuw te draaien. |
| F4 | De redeneertekst wordt **gesegmenteerd** in stappen (zie §5) en elke stap krijgt een type: *vraag herformuleren, aanname, berekening/afleiding, controle, twijfel/correctie, zijspoor, conclusie*. |
| F5 | Tussen stappen worden **relaties** gelegd: *volgt uit*, *corrigeert*, *verwerpt*, *alternatief voor*, *verwijst naar*. Zo ontstaan vertakkingen en terugkeerpunten. |
| F6 | De graaf is **interactief**: zoomen, inklappen per fase, klik op een knoop toont de samenvatting (brontekst na opt-in, zie N3), positie in de trace, tokenaantal, type en relaties. |
| F7 | De gebruiker kan knopen **annoteren** (vrije tekst, label "fout", "cruciaal", "twijfelachtig") en het type corrigeren. |
| F8 | **Export**: JSON (verliesloos, herlaadbaar), CSV (knopen- en randentabel), GraphML, Markdown-rapport, PDF-rapport. |
| F9 | **Vergelijken**: twee traces (andere modellen of instellingen, zelfde vraag) naast elkaar tonen. *(Should have.)* |
| F10 | Een duidelijke **disclaimer** bij elke trace: redeneertekst is modeluitvoer, geen bewezen verklaring van het interne proces. |

## 3. Niet-functionele requirements
| ID | Requirement |
|---|---|
| N1 | **Privacy (GDPR)**: alles draait lokaal; geen telemetrie, geen uploads. Een externe inference-server is een expliciete gebruikerskeuze en wordt in de UI zichtbaar gemaakt. |
| N2 | **Transparantie (EU AI Act)**: disclaimer (F10) en vermelding van model, versie en parameters in elke export. |
| N3 | **Ruwe redeneertekst standaard verborgen** (aanbeveling OpenAI voor gpt-oss, door de PO toegepast op alle modellen): knopen tonen standaard een **samenvatting** van de stap. De ruwe tekst verschijnt pas na een bewuste keuze van de gebruiker ("Toon ruwe tekst"), met een waarschuwing dat ze schadelijke inhoud of systeeminstructies kan bevatten. Exports bevatten standaard alleen samenvattingen; ruwe tekst exporteren is een expliciete optie. |
| N4 | **Performance**: een trace van 5.000 tokens is binnen 10 s na het antwoord als graaf zichtbaar op een gewone laptop (heuristische segmentatie). |
| N5 | **Toegankelijkheid**: graaf heeft een lijst-/boomweergave als alternatief, volledig bedienbaar met toetsenbord (WCAG 2.1 AA). |
| N6 | **Taal**: UI in Nederlands, Engels en Frans (i18n vanaf de start; Frans op vraag van de PO, 2026-12-23). Rapporten (PDF, Markdown) en de opdrachtregel zijn in het Nederlands. |
| N7 | **Licentie**: GPL-3.0; afhankelijkheden moeten compatibel zijn. Modelgewichten worden niet meegeleverd. |
| N8 | **Security**: geen `pickle`-modelbestanden laden; importbestanden valideren tegen een JSON-schema. |

## 4. Architectuur
```
┌──────────────── UI (React + TypeScript) ─────────────────┐
│ graafweergave · detailpaneel · annotaties · export       │
└───────────────▲──────────────────────────────────────────┘
                │ HTTP + Server-Sent Events (localhost)
┌───────────────┴──────────── Kern (Python) ───────────────┐
│ adapters → trace-model → segmentatie → graaf → exporters │
└──────────────────────────────────────────────────────────┘
 Webapp:    `mapme serve` start de kern en serveert de UI op localhost.
 Desktop:   Tauri-app met dezelfde UI en de kern als meegeleverd proces (sidecar).
```
**Waarom Python voor de kern:** de modelinterne analyse van Fase 2 (`circuit-tracer`, PyTorch) is Python;
één kern voor beide fasen. **Waarom Tauri:** klein installatiebestand, draait op Windows (ook ARM64), macOS en Linux.

### 4.1 Adapters (modelbronnen)
| Adapter | Hoe de redeneertekst binnenkomt | Modellen |
|---|---|---|
| Ollama | `message.thinking` naast `message.content`; `think` = true/false of niveau (`low`/`medium`/`high` voor gpt-oss) | DeepSeek-R1, Qwen3, gpt-oss en andere thinking-modellen |
| OpenAI-compatibel (vLLM, llama.cpp-server, LM Studio) | `reasoning`/`reasoning_content`-veld, of `<think>`-tags in de tekst | idem, plus zeer grote modellen zoals Amazon Ergo op een server |
| Ruwe tekst / import | parser voor `<think>…</think>` en het Harmony-formaat (`analysis`-kanaal) | elke bron |

Nieuwe modellen worden ondersteund door een adapter of een parserregel toe te voegen, niet door de kern aan te passen.

## 5. Segmentatie en relaties
Twee modi, kiesbaar per trace:
1. **Heuristisch (standaard, offline, snel)**: splitsen op alinea's en discourse-markers ("Wait", "Alternatively",
   "Let me check", "So", "Hmm", en Nederlandse/Chinese equivalenten); type en relaties via regels.
2. **Model-geassisteerd (optioneel)**: een klein lokaal model labelt stappen en relaties. Resultaat wordt
   als suggestie getoond; de gebruiker kan corrigeren (F7).
Elke knoop bewaart de exacte tekenposities in de originele trace, zodat niets verloren gaat.

## 6. Datamodel (JSON, versie 1)
```json
{
  "schema": "mapme.trace/1",
  "meta": { "model": "qwen3:8b", "adapter": "ollama", "params": {"think": true},
            "created": "2026-12-20T13:00:00Z", "disclaimer": "…" },
  "prompt": "…", "thinking": "…", "answer": "…",
  "nodes": [ { "id": "n1", "type": "assumption", "span": [0, 142], "tokens": 31,
               "summary": "…", "annotations": [] } ],
  "edges": [ { "source": "n1", "target": "n2", "type": "follows_from" } ]
}
```
CSV = `nodes.csv` + `edges.csv`; GraphML = zelfde knopen/randen met attributen; Markdown/PDF = rapport met
metadata, disclaimer, samenvatting, stappenlijst en graafafbeelding.

## 7. Technologiekeuzes (voorstel)
| Onderdeel | Keuze |
|---|---|
| Kern | Python 3.12, FastAPI, Pydantic, `uv` voor packaging |
| Graaf-UI | React + TypeScript + Vite, Cytoscape.js (grote grafen, layouts, open-source MIT) |
| Desktop | Tauri 2 met Python-sidecar |
| PDF | fpdf2 (pure Python; WeasyPrint vervangen omdat die op Windows GTK/Pango vraagt, zie §11) |
| Tests | pytest (kern), Vitest + Playwright (UI), golden traces per model als fixtures |
| CI | GitHub Actions: lint (ruff, eslint), tests, build; evals bij wijziging van `CLAUDE.md`/skills/hooks |

## 8. Risico's en mitigaties
| Risico | Mitigatie |
|---|---|
| Redeneertekst is niet trouw aan het interne proces | Disclaimer (F10); Fase 2 voegt interne analyse toe |
| Formaten wijzigen per modelversie | Adapters + golden-trace-tests per model |
| Heuristische segmentatie is onnauwkeurig | Correctie door gebruiker; model-geassisteerde modus; eval-set met handmatig gelabelde traces |
| Grote modellen (Ergo) draaien niet lokaal | OpenAI-compatibele adapter naar eigen server; zichtbaar gemarkeerd (N1) |
| Schadelijke inhoud in ruwe CoT | Standaard samenvattingen; ruwe tekst alleen na opt-in met waarschuwing (N3) |

## 9. Acceptatiecriteria versie 1
1. F1–F8 en F10 werken met DeepSeek-R1, Qwen3 en gpt-oss via Ollama, en met minstens één model via de OpenAI-compatibele adapter.
2. Succescriteria 1–4 uit `intent.md` zijn aangetoond met een testverslag.
3. JSON-export → import geeft een identieke graaf (round-trip-test).
4. Webapp en desktopapp (Windows en één ander OS) starten zonder internetverbinding.

## 10. Statistieken (AI-native SDLC)
- Snelheid: doorlooptijd van goedgekeurde `spec.md` tot gemergede PR per stap van `plan.md`.
- Kwaliteit: aantal regressies per release, gemeten met de golden-trace-tests.

## 11. Beslissingen van de product owner
- 2026-12-20: spec goedgekeurd (merge van PR #2).
- 2026-12-20: N3 aangescherpt: aanbeveling om ruwe CoT niet ongefilterd te tonen wordt gevolgd voor alle modellen.
- 2026-12-20 (stap 10, technische keuze ter bevestiging): PDF via fpdf2 i.p.v. WeasyPrint, zodat rapporten ook op Windows/ARM zonder extra systeembibliotheken werken. Lettertypen komen van het besturingssysteem.
