"""Generate the attribution-graph fixtures in tests/fixtures/internals/.

The graphs are built with circuit-tracer's own frontend models (``Node.feature_node``,
``Node.logit_node``, ...), so node ids, jsNodeIds and field names are exactly what
``circuit_tracer.utils.create_graph_files`` writes. Weights are synthetic: no model ran.

Usage: python -I scripts/make_internals_fixtures.py <path to .../frontend/graph_models.py>
"""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "internals"


def load_models(path: str):
    spec = importlib.util.spec_from_file_location("ct_graph_models", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build(gm, *, slug, scan, tokens, n_layers, targets, seed, transcoders=()):
    rng = random.Random(seed)
    Node = gm.Node
    nodes = [Node.token_node(pos, 1000 + pos) for pos in range(len(tokens))]
    last = len(tokens) - 1
    for layer in range(n_layers):
        for pos in rng.sample(range(len(tokens)), k=min(3, len(tokens))):
            feat = rng.randrange(0, 163_840)
            nodes.append(
                Node.feature_node(
                    layer,
                    pos,
                    feat,
                    influence=round(rng.random(), 4),
                    activation=round(rng.uniform(0.5, 12), 3),
                )
            )
        nodes.append(Node.error_node(layer, last, influence=round(rng.random() * 0.3, 4)))
    for i, (tok, prob) in enumerate(targets):
        nodes.append(
            Node.logit_node(last, 2000 + i, tok, n_layers, target_logit=i == 0, token_prob=prob)
        )

    def layer_no(n):
        return -1 if n.layer == "E" else int(n.layer)

    links = []
    for dst in nodes:
        if dst.layer == "E":
            continue
        srcs = [n for n in nodes if layer_no(n) < layer_no(dst) and n.ctx_idx <= dst.ctx_idx]
        for src in rng.sample(srcs, k=min(3, len(srcs))):
            links.append(
                {
                    "source": src.node_id,
                    "target": dst.node_id,
                    "weight": round(rng.uniform(-1.5, 3.0), 4),
                }
            )
    used = {e["source"] for e in links} | {e["target"] for e in links}
    nodes = [n for n in nodes if n.node_id in used or n.feature_type in ("embedding", "logit")]
    meta = gm.Metadata(
        slug=slug,
        scan=scan,
        transcoder_list=list(transcoders),
        prompt_tokens=tokens,
        prompt="".join(tokens),
        node_threshold=0.8,
    )
    q = gm.QParams(pinnedIds=[], supernodes=[], linkType="both", clickedId="", sg_pos="")
    return gm.Model(metadata=meta, qParams=q, nodes=nodes, links=links)


def main() -> None:
    gm = load_models(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    graphs = {
        "qwen3_capital.json": build(
            gm,
            slug="qwen3-hoofdstad",
            scan="qwen3-0.6b",
            tokens=["<|im_start|>", "De", " hoofdstad", " van", " België", " is"],
            n_layers=6,
            targets=[(" Brussel", 0.81), (" Antwerpen", 0.06)],
            seed=1,
        ),
        "gptoss_vat.json": build(
            gm,
            slug="gptoss-btw",
            scan="custom-gpt-oss-20b",
            tokens=["<|start|>", "BTW", " op", " voeding", " in", " België", ":", " 6"],
            n_layers=8,
            targets=[("%", 0.92), (" procent", 0.04), (",", 0.01)],
            seed=2,
            transcoders=["example/clt-gpt-oss-20b"],
        ),
    }
    for name, model in graphs.items():
        (OUT / name).write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")
        data = json.loads((OUT / name).read_text())
        print(name, len(data["nodes"]), "nodes", len(data["links"]), "links")


if __name__ == "__main__":
    main()
