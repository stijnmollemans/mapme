# Spec: MapMe fase 2, attributiegrafen
Status: APPROVED (PO Stijn, 2026-12-21) · Gebaseerd op: intent-fase2.md (APPROVED, merge 0bd3e17) · Datum: 2026-12-21 · Product owner: Stijn

## 1. Doel
MapMe toont naast de redeneergraaf van v1 een **attributiegraaf**: welke interne kenmerken (features) van het
model een gekozen uitvoer veroorzaakten. Daarnaast komt een **stapinvloed**-weergave, die per redeneerstap toont
op welke eerdere stappen het model intern steunde. Die vergelijkt MapMe met de tekstuele relaties van v1.
Rekenen gebeurt lokaal; grafen die elders gemaakt zijn, kunnen worden ingelezen (PO-beslissing 2026-12-21).

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| G1 | **Graaf importeren**: een JSON-graaf van `circuit-tracer` (pydantic-model `metadata`, `qParams`, `nodes`, `links`; schema_version 1) inlezen, valideren en tonen. Er is geen model of GPU voor nodig. |
| G2 | **Graaf berekenen (lokaal)**: voor een prompt en een gekozen doeltoken draait MapMe `circuit-tracer` met een ondersteund model en de bijbehorende transcoderset. Standaard is dat Qwen3-0.6B of -1.7B; Qwen3 tot 14B en gpt-oss-20b mogen als de hardware volstaat. |
| G3 | **Doel kiezen**: de gebruiker kiest een token in het antwoord, of het laatste token van een redeneerstap. Standaard gebruikt MapMe de waarschijnlijkste volgende tokens (salient logits). |
| G4 | **Doorklikbare attributiegraaf**: lagen van onder (invoertokens) naar boven (uitvoer). Knopen zijn features, invoertokens, foutknopen en logits; randen dragen een gewicht. Een klik toont de laag, de positie, de activatie, de invloed, het label (indien beschikbaar) en de sterkste in- en uitgaande randen. Er is een drempelschuif voor knopen en randen. |
| G5 | **Stapinvloed**: voor een gekozen redeneerstap S rekent MapMe de attributie van S's laatste token met als context de vraag plus de redenering tot en met S. De invloed van de invoertokens wordt per eerdere stap opgeteld. Dat levert "S steunt intern op stap X (y %)" op, getoond naast de v1-relaties van S. |
| G6 | **Vergelijking tekst ↔ intern**: in de stapinvloed markeert MapMe waar een tekstuele relatie (v1) intern weinig invloed heeft, en waar een eerdere stap intern veel invloed heeft zonder tekstuele relatie. |
| G7 | **Feature-labels**: standaard toont MapMe de laag en de index. Labels van Neuronpedia ophalen kan alleen na expliciete toestemming. Dan gaan alleen het model-id, de laag en de feature-index naar buiten, nooit de prompt. Opgehaalde labels worden lokaal gecachet. |
| G8 | **Export**: de attributiegraaf naar JSON (het circuit-tracer-formaat, dus herlaadbaar), GraphML en CSV; de stapinvloed naar CSV. Markdown- en PDF-rapporten krijgen een sectie "Interne analyse" met de topfeatures en de stapinvloed. |
| G9 | **Externe rekenserver** (optioneel): een eigen MapMe-server met GPU. Alleen na expliciete toestemming en zichtbaar gemarkeerd, net als N1 in v1. |

## 3. Niet-functionele requirements
| ID | Requirement |
|---|---|
| M1 | **Optionele uitbreiding**: fase 2 is een Python-extra (`mapme[internals]`: torch, circuit-tracer). Zonder die extra werken v1 en G1 (importeren en tonen) wel. De v1-desktopinstaller blijft klein; G2 komt als aparte download. |
| M2 | **Performance**: Qwen3-1.7B, prompt van hoogstens 64 tokens: graaf binnen 5 minuten op CPU of Apple-chip en binnen 1 minuut op een NVIDIA-GPU van 16 GB. De UI toont tussenstappen (laden, attributie, snoeien) en kan annuleren. |
| M3 | **Security (N8)**: MapMe laadt **nooit** `.pt`- of pickle-bestanden. `Graph.from_pt` van circuit-tracer gebruikt `torch.load(weights_only=False)` en blijft dus verboden. Een import is alleen JSON, gevalideerd tegen het schema, met een limiet op grootte en aantal knopen. Modellen en transcoders worden alleen als `safetensors` geladen, van de vaste Hugging Face-repo's per transcoderset. |
| M4 | **Privacy (GDPR)**: standaard lokaal; geen telemetrie. Het downloaden van modellen en transcoders vraagt een bevestiging met de grootte. Er wordt geen prompt naar buiten gestuurd, behalve bij G9 na toestemming. |
| M5 | **Transparantie (EU AI Act)**: elke attributiegraaf toont de disclaimer "beschrijft een vervangend model dat het echte model benadert". Daarbij staan de transcoderset en het **niet-verklaarde deel** (aandeel van de foutknopen in de invloed). |
| M6 | **Licenties**: circuit-tracer is MIT. Per transcoderset en model toont MapMe de licentie (bv. Gemma-voorwaarden) voor de download. Gewichten worden niet meegeleverd. |
| M7 | **Toegankelijkheid**: net als v1 is er een lijst- of tabelalternatief voor de attributiegraaf en de stapinvloed. |

## 4. Architectuur
- **`mapme.internals`** (nieuw Python-pakket):
  - `registry`: ondersteunde modellen en transcodersets (HF-repo, licentie, grootte, minimaal geheugen).
  - `attribute`: wrapper rond `circuit_tracer.attribute` die in het geheugen blijft. De graaf gaat via `prune_graph` direct naar ons JSON-model, zonder `.pt`-bestanden.
  - `importer`: valideert circuit-tracer-JSON met eigen pydantic-modellen.
  - `step_influence`: koppelt invoertokens aan v1-stappen (via de tekenposities uit v1) en telt de invloed op.
- **Server**: nieuwe endpoints `/api/internals/{import,run,models,labels}` en `/api/traces/{id}/internals`. Een run duurt lang, daarom: achtergrondtaak, voortgang via SSE en annuleren.
- **UI**: een tab "Intern" naast Graaf, Lijst en Vergelijken. Cytoscape met een gelaagde preset-layout (lagen als rijen, tokenposities als kolommen), plus een stapinvloedtabel in het detailpaneel van een stap.
- **Desktop**: v1-installer ongewijzigd. G2 vraagt in v1 van fase 2 een Python-omgeving met de extra; een aparte "internals"-sidecar is voor later.

## 5. Datamodel
- Trace-schema `mapme.trace/2`: v1 plus een optioneel `internals`-object met:
  - `graphs`: een lijst grafen in het circuit-tracer-formaat, plus `target` (token, positie, stap-id) en `unexplained`;
  - `step_influence`: per stap een lijst van {stap, aandeel}.
- Een `mapme.trace/1`-bestand blijft inleesbaar.

## 6. UX-flows
1. *Importeren*: tab Intern → "Graaf inlezen" → JSON kiezen → graaf. Dit werkt ook zonder trace.
2. *Berekenen*: trace geopend → tab Intern → model kiezen (met download en licentie) → doeltoken of stap kiezen → voortgang → graaf.
3. *Stapinvloed*: stap selecteren → knop "Interne invloed" → tabel en markering in het spindiagram.

## 7. Risico's en mitigaties
| Risico | Mitigatie |
|---|---|
| Attributie is te traag op een laptop | Standaard Qwen3-0.6B, korte context, offload naar CPU, annuleren; import als alternatief |
| Het model in de trace (bv. qwen3:8b via Ollama) is niet hetzelfde als het model voor attributie | MapMe toont expliciet welk model geanalyseerd is. Stapinvloed kan alleen met identieke tekst. Een verschil in modelversie krijgt een waarschuwing. |
| Pickle via `.pt` | Niet ondersteund (M3), met een test die dat afdwingt |
| Grote downloads (GB's) | Bevestiging met grootte; hergebruik van de Hugging Face-cache |
| Breaking changes in circuit-tracer | Versie pinnen (`~=0.5.5`); golden JSON-grafen als fixtures |

## 8. Acceptatiecriteria
1. G1, G4 en G8 werken met minstens 2 echte circuit-tracer-grafen (fixtures), zonder torch geïnstalleerd.
2. G2 en G5 werken met Qwen3-0.6B op CPU in CI (korte prompt), en met Qwen3-1.7B volgens M2 op de pc van de PO.
3. Succescriteria 1–5 uit `intent-fase2.md` zijn aangetoond in een testverslag.
4. Een `.pt`-bestand wordt geweigerd (test).

## 9. Beslissingen
- 2026-12-21 (PO): rekenen lokaal + import; externe GPU-server alleen met toestemming (G9).
