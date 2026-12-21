# Attributiegrafen (fixtures fase 2)

Twee grafen in het exacte JSON-formaat van circuit-tracer 0.5.5 (`create_graph_files`).
Ze zijn gemaakt met de eigen frontend-modellen van circuit-tracer, zodat knoop-id's, `jsNodeId`'s
en veldnamen kloppen. De gewichten zijn **synthetisch**: er draaide geen model.

Opnieuw maken: `python -I scripts/make_internals_fixtures.py <pad naar circuit_tracer/frontend/graph_models.py>`.

Echte grafen van Qwen3-0.6B komen erbij in plan-stap 6 (lokaal berekenen in CI), zoals
acceptatiecriterium 1 van `spec-fase2.md` vraagt.
