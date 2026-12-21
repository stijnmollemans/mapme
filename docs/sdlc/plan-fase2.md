# Plan: MapMe fase 2, attributiegrafen
Gebaseerd op: spec-fase2.md (APPROVED, PO Stijn 2026-12-21)

Elke stap is één PR, met tests, en verwijst naar de requirements uit `spec-fase2.md`.
Risiconiveau: stappen 1–5 en 9 *Routine*; stap 2 (import en validatie, M3) en stap 7 (externe diensten, M4/G7) *Kritiek*.

## Stappen
- [x] 1. **Fixtures en schema**: 2 echte circuit-tracer-JSON-grafen als golden fixtures (klein, met bron en licentie),
      pydantic-modellen voor `metadata`, `qParams`, `nodes`, `links`; trace-schema `mapme.trace/2` met optioneel
      `internals`, `mapme.trace/1` blijft inleesbaar. *(§5, G1)*
- [x] 2. **Importer en endpoint**: `mapme.internals.importer` valideert JSON; `/api/internals/import`.
      Weigert `.pt`, pickle en elk niet-JSON-bestand (test met een kwaadaardige pickle die niets mag uitvoeren).
      Werkt zonder torch (CI-job zonder extra). *(G1, M1, M3)*
- [x] 3. **Tab "Intern" in de UI**: gelaagde Cytoscape-layout (lagen als rijen, tokenposities als kolommen),
      klik op knoop toont laag, positie, activatie en sterkste in- en uitgaande randen; drempelschuif;
      disclaimer met transcoderset en niet-verklaard deel; lijstalternatief. *(G4, M5, M7)*
- [x] 4. **Export**: attributiegraaf naar JSON (herlaadbaar), GraphML en CSV; sectie "Interne analyse" in
      Markdown en PDF. *(G8)*
- [x] 5. **Registry en extra**: `mapme[internals]` (torch, `circuit-tracer~=0.5.5`), `mapme.internals.registry`
      met modellen, transcodersets, licentie, grootte en geheugen; `/api/internals/models`.
      Downloadbevestiging met grootte en licentie in de UI. *(G2, M1, M4, M6)*
- [x] 6. **Lokaal berekenen**: `mapme.internals.attribute` (in geheugen, `prune_graph`, geen `.pt`),
      `/api/internals/run` als achtergrondtaak met SSE-voortgang en annuleren; doeltoken kiezen.
      CI-test met Qwen3-0.6B op CPU en korte prompt (aparte, trage job). *(G2, G3, M2, M3)*
- [x] 7. **Feature-labels (opt-in)**: Neuronpedia-labels alleen na toestemming; test dat alleen model-id, laag en
      feature-index het netwerk verlaten. *(G7, M4)*
- [x] 8. **Stapinvloed en vergelijking**: `mapme.internals.step_influence` koppelt invoertokens via de
      tekenposities uit v1 aan stappen en telt de invloed op; knop "Interne invloed", tabel en markering in het
      spindiagram; afwijkingen tekst ↔ intern gemarkeerd; CSV-export. *(G5, G6, G8)*
- [ ] 9. **Externe rekenserver (optioneel, uitgesteld)**: G9 met toestemming en zichtbare markering, zoals N1 in v1. *(G9, M4)*
- [x] 10. **Testverslag fase 2**: acceptatiecriteria §8 en succescriteria uit `intent-fase2.md`; M2-meting op
      de pc van de PO blijft een PO-test.

## Volgorde en afhankelijkheden
1 → 2 → 3 → 4 werkt zonder torch en levert al waarde op (import van elders berekende grafen).
5 → 6 → 8 vraagt de extra. 7 en 9 zijn los en kunnen later.
