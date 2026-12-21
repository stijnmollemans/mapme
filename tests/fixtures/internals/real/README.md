# Echte attributiegrafen (Qwen3-0.6B)

Berekend door de workflow **Internals** (GitHub Actions, CPU) met circuit-tracer 0.5.5,
model `Qwen/Qwen3-0.6B` en transcoders `mwhanna/qwen3-0.6b-transcoders-lowl0`,
`max_feature_nodes=256` (NL-prompts) of `512` (EN-prompt), gesnoeid met node 0.8 / edge 0.98.

| Bestand | Prompt |
|---|---|
| `qwen3_0.6b_capital.json` | The capital of Belgium is |
| `qwen3_0.6b_nl_hoofdstad.json` | De hoofdstad van België is |

Opnieuw maken: draai de workflow Internals; de grafen staan als `MAPME-GRAPH`-regels in het joblog
en als artefact `internals-graphs`.
