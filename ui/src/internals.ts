import type { AttrLink, AttrNode, AttributionGraph, EdgeType, StepShare, TraceView } from "./types";

/** Layer order bottom-up: embeddings, transcoder layers, logits. */
export function layerIndex(layer: string): number {
  return layer === "E" ? -1 : Number(layer);
}

/** Largest |weight|. A loop: spreading over 100,000 links into Math.max overflows the stack. */
export const maxWeight = (links: AttrLink[]): number =>
  links.reduce((max, l) => Math.max(max, Math.abs(l.weight)), 0);

/** Strongest links first; keep those with |weight| >= threshold × the largest |weight|. */
export function filterGraph(graph: AttributionGraph, threshold: number): AttributionGraph {
  const max = maxWeight(graph.links);
  const links = graph.links.filter((l) => max > 0 && Math.abs(l.weight) >= threshold * max);
  const used = new Set(links.flatMap((l) => [l.source, l.target]));
  const nodes = graph.nodes.filter(
    (n) => used.has(n.node_id) || n.feature_type === "embedding" || n.feature_type === "logit",
  );
  return { ...graph, nodes, links };
}

export const NODE_W = 120;
export const ROW = 150;

/**
 * Layered layout: rows are layers (embeddings at the bottom), columns are token positions.
 * Nodes that share a cell sit side by side; each column is as wide as its fullest cell.
 */
export function layeredPositions(graph: AttributionGraph): Map<string, { x: number; y: number }> {
  const layers = [...new Set(graph.nodes.map((n) => n.layer))]
    .sort((a, b) => layerIndex(a) - layerIndex(b));
  const row = new Map(layers.map((l, i) => [l, i]));
  const cells = new Map<string, string[]>();
  for (const n of graph.nodes) {
    const key = `${n.layer}|${n.ctx_idx}`;
    cells.set(key, [...(cells.get(key) ?? []), n.node_id]);
  }
  const positions = [...new Set(graph.nodes.map((n) => n.ctx_idx))].sort((a, b) => a - b);
  const width = (pos: number) => Math.max(1, ...layers.map((l) => cells.get(`${l}|${pos}`)?.length ?? 0))
    * (NODE_W + 10) + 20;
  const centre = new Map<number, number>();
  let x = 0;
  for (const pos of positions) {
    centre.set(pos, x + width(pos) / 2);
    x += width(pos);
  }
  const out = new Map<string, { x: number; y: number }>();
  for (const n of graph.nodes) {
    const cell = cells.get(`${n.layer}|${n.ctx_idx}`)!;
    const k = cell.indexOf(n.node_id);
    out.set(n.node_id, {
      x: centre.get(n.ctx_idx)! + (k - (cell.length - 1) / 2) * (NODE_W + 10),
      y: (layers.length - 1 - (row.get(n.layer) ?? 0)) * ROW,
    });
  }
  return out;
}

export function tokenAt(graph: AttributionGraph, pos: number): string {
  const tok = graph.metadata.prompt_tokens[pos];
  return tok ? JSON.stringify(tok) : `#${pos}`;
}

/** Short label: token for embeddings, output for logits, L<layer>/F<index> for features. */
export function nodeLabel(graph: AttributionGraph, n: AttrNode): string {
  switch (n.feature_type) {
    case "embedding":
      return tokenAt(graph, n.ctx_idx);
    case "logit":
      return n.clerp || `logit ${n.feature} (p=${n.token_prob.toFixed(2)})`;
    case "mlp reconstruction error":
      return `L${n.layer} fout`;
    default:
      return n.clerp || `L${n.layer}/F${featureIndex(n)}`;
  }
}

/** Feature node ids are `${layer}_${index}_${pos}` in circuit-tracer. */
export function featureIndex(n: AttrNode): string {
  return n.node_id.split("_")[1] ?? String(n.feature);
}

export function strongest(
  graph: AttributionGraph, nodeId: string, dir: "in" | "out", k = 5,
): AttrLink[] {
  return graph.links
    .filter((l) => (dir === "in" ? l.target : l.source) === nodeId)
    .sort((a, b) => Math.abs(b.weight) - Math.abs(a.weight))
    .slice(0, k);
}

export const PROMPT_STEP = "prompt";
/** Same thresholds as mapme.internals.step_influence (spec-fase2 G6). */
export const LOW = 0.05;
export const HIGH = 0.2;

/** Same limits as mapme.internals.step_influence (spec-fase6 L2). */
const ODDS_FACTOR = 2;
const MIN_CHANGE = 0.02;
export type Effect = "helps" | "little" | "opposes";

/** Does a step make the answer likelier? Compares the odds with and without it. */
export function effectOf(probability: number, without: number): Effect {
  if (Math.abs(probability - without) < MIN_CHANGE) return "little";
  const odds = (p: number) => {
    const q = Math.min(Math.max(p, 1e-9), 1 - 1e-9);
    return q / (1 - q);
  };
  const ratio = odds(without) / odds(probability);
  if (ratio >= ODDS_FACTOR) return "opposes";
  return ratio <= 1 / ODDS_FACTOR ? "helps" : "little";
}

export interface InfluenceRow {
  step: string;
  share: number;
  relation: EdgeType | null;
  flag: "text_without_internal" | "internal_without_text" | null;
  effect: Effect | null;
  without: number | null;
}

/** Earlier steps of `nodeId`: internal share next to the textual relation (G6). */
export function compareInfluence(trace: TraceView, nodeId: string, shares: StepShare[]): InfluenceRow[] {
  const share = new Map(shares.map((s) => [s.step, s.share]));
  const related = new Map(
    trace.edges.filter((e) => e.source === nodeId && e.target !== nodeId).map((e) => [e.target, e.type]),
  );
  const earlier = [PROMPT_STEP];
  for (const n of trace.nodes) {
    if (n.id === nodeId) break;
    earlier.push(n.id);
  }
  const measured = trace.internals?.step_effects?.[nodeId];
  return earlier.map((step) => {
    const relation = related.get(step) ?? null;
    const value = share.get(step) ?? 0;
    let flag: InfluenceRow["flag"] = null;
    if (relation && value < LOW) flag = "text_without_internal";
    else if (!relation && step !== PROMPT_STEP && value >= HIGH) flag = "internal_without_text";
    const without = measured?.without[step] ?? null;
    const effect = measured && without !== null ? effectOf(measured.probability, without) : null;
    return { step, share: value, relation, flag, effect, without };
  });
}

/** Steps with a strong internal influence on `nodeId`, for marking in the spider diagram. */
export function influentialSteps(trace: TraceView, nodeId: string): string[] {
  return (trace.internals?.step_influence[nodeId] ?? [])
    .filter((s) => s.share >= HIGH && s.step !== PROMPT_STEP && s.step !== nodeId)
    .map((s) => s.step);
}
