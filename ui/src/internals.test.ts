import gptoss from "../../tests/fixtures/internals/gptoss_vat.json?raw";
import qwen from "../../tests/fixtures/internals/qwen3_capital.json?raw";
import { featureIndex, filterGraph, layeredPositions, nodeLabel, strongest } from "./internals";
import type { AttributionGraph } from "./types";

const graph: AttributionGraph = JSON.parse(qwen);

it("both fixtures lay out every node", () => {
  const other: AttributionGraph = JSON.parse(gptoss);
  expect(layeredPositions(other).size).toBe(other.nodes.length);
});

it("puts embeddings in the bottom row and logits in the top row", () => {
  const pos = layeredPositions(graph);
  const ys = (type: string) => graph.nodes.filter((n) => n.feature_type === type)
    .map((n) => pos.get(n.node_id)!.y);
  expect(Math.min(...ys("embedding"))).toBe(Math.max(...[...pos.values()].map((p) => p.y)));
  expect(Math.max(...ys("logit"))).toBe(0);
  expect(pos.size).toBe(graph.nodes.length);
});

it("threshold keeps the strongest links and always the tokens and logits", () => {
  const all = filterGraph(graph, 0);
  const strict = filterGraph(graph, 0.8);
  expect(all.links).toHaveLength(graph.links.length);
  expect(strict.links.length).toBeLessThan(all.links.length);
  expect(strict.links.length).toBeGreaterThan(0);
  const max = Math.max(...graph.links.map((l) => Math.abs(l.weight)));
  expect(strict.links.every((l) => Math.abs(l.weight) >= 0.8 * max)).toBe(true);
  const kept = new Set(strict.nodes.map((n) => n.node_id));
  graph.nodes.filter((n) => n.feature_type === "embedding" || n.feature_type === "logit")
    .forEach((n) => expect(kept.has(n.node_id)).toBe(true));
});

it("labels tokens, features and outputs; hidden tokens fall back to positions", () => {
  const emb = graph.nodes.find((n) => n.feature_type === "embedding" && n.ctx_idx === 4)!;
  expect(nodeLabel(graph, emb)).toBe('" België"');
  const feat = graph.nodes.find((n) => n.feature_type === "cross layer transcoder")!;
  expect(nodeLabel(graph, feat)).toBe(`L${feat.layer}/F${featureIndex(feat)}`);
  const target = graph.nodes.find((n) => n.is_target_logit)!;
  expect(nodeLabel(graph, target)).toContain("Brussel");
  const hidden = { ...graph, metadata: { ...graph.metadata, prompt_tokens: graph.metadata.prompt_tokens.map(() => "") } };
  expect(nodeLabel(hidden, emb)).toBe("#4");
});

it("lists the strongest incoming links first", () => {
  const target = graph.nodes.find((n) => n.is_target_logit)!;
  const links = strongest(graph, target.node_id, "in");
  expect(links.length).toBeGreaterThan(0);
  for (let i = 1; i < links.length; i++) {
    expect(Math.abs(links[i - 1].weight)).toBeGreaterThanOrEqual(Math.abs(links[i].weight));
  }
});

it("nodes in the same row never overlap", () => {
  for (const g of [graph, JSON.parse(gptoss) as AttributionGraph]) {
    const pos = [...layeredPositions(g).values()];
    for (const a of pos) {
      for (const b of pos) {
        if (a !== b && a.y === b.y) expect(Math.abs(a.x - b.x)).toBeGreaterThanOrEqual(120);
      }
    }
  }
});
