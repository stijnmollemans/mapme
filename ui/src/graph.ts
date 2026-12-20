import type { ElementDefinition } from "cytoscape";
import type { Lang } from "./i18n";
import { NODE_LABELS } from "./i18n";
import type { NodeType, TraceView } from "./types";

// Fill colours with dark text (contrast ≥ 4.5:1). The type is also written in the label,
// so colour is never the only cue (WCAG 1.4.1).
export const NODE_COLORS: Record<NodeType, string> = {
  rephrase: "#dbeafe",
  assumption: "#fef3c7",
  derivation: "#e5e7eb",
  check: "#d1fae5",
  correction: "#fee2e2",
  tangent: "#ede9fe",
  conclusion: "#bbf7d0",
};

export function toElements(trace: TraceView, lang: Lang): ElementDefinition[] {
  const nodes = trace.nodes.map((n, i) => ({
    data: {
      id: n.id,
      label: `${i + 1}. ${NODE_LABELS[lang][n.type]}\n${n.summary}`,
      type: n.type,
      color: NODE_COLORS[n.type],
    },
  }));
  const edges = trace.edges.map((e, i) => ({
    // Draw in reading order: from the earlier step (target) to the later one (source).
    data: { id: `e${i}`, source: e.target, target: e.source, type: e.type },
  }));
  return [...nodes, ...edges];
}

export function relationsOf(trace: TraceView, nodeId: string) {
  return trace.edges
    .filter((e) => e.source === nodeId || e.target === nodeId)
    .map((e) => ({ ...e, outgoing: e.source === nodeId }));
}
