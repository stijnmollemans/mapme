import type { ElementDefinition } from "cytoscape";
import type { Lang } from "./i18n";
import { LABEL_NAMES, NODE_LABELS } from "./i18n";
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

// Stronger outline per type for the spider diagram.
export const NODE_BORDERS: Record<NodeType, string> = {
  rephrase: "#2563eb",
  assumption: "#d97706",
  derivation: "#6b7280",
  check: "#059669",
  correction: "#dc2626",
  tangent: "#7c3aed",
  conclusion: "#15803d",
};

export function toElements(trace: TraceView, lang: Lang): ElementDefinition[] {
  const nodes = trace.nodes.map((n, i) => ({
    data: {
      id: n.id,
      label: `${i + 1}. ${NODE_LABELS[lang][n.type]}${flags(n.annotations, lang)}\n${n.summary}`,
      type: n.type,
      color: NODE_COLORS[n.type],
      border: NODE_BORDERS[n.type],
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

/** Annotation labels as text, e.g. " [fout]", so they show in graph and list. */
export function flags(annotations: TraceView["nodes"][number]["annotations"], lang: Lang): string {
  const labels = [...new Set(annotations.map((a) => a.label).filter((l) => l !== null))];
  return labels.map((l) => ` [${LABEL_NAMES[lang][l]}]`).join("");
}

export const CENTER_ID = "__prompt";

export interface Point { x: number; y: number }

/**
 * Spider layout: the question in the centre, steps around it clockwise from the top
 * in reading order. Up to `perRing` steps sit on one circle; longer traces wind outward
 * as a spiral so that labels never overlap.
 */
export function spiderPositions(count: number, perRing = 8, gap = 240): Point[] {
  const out: Point[] = [];
  const perTurn = Math.min(Math.max(count, 3), perRing);
  // Radius large enough that neighbouring steps on the circle are `gap` apart.
  const ring = Math.max(260, Math.round((perTurn * gap) / (2 * Math.PI)));
  for (let i = 0; i < count; i++) {
    const angle = -Math.PI / 2 + (2 * Math.PI * i) / perTurn;
    const radius = count <= perRing ? ring : ring + (ring * 0.8 * i) / perTurn;
    out.push({ x: Math.round(radius * Math.cos(angle)), y: Math.round(radius * Math.sin(angle)) });
  }
  return out;
}

/** Elements for the spider diagram: a centre node for the question, spokes, and the steps. */
export function toSpiderElements(trace: TraceView, lang: Lang, centerLabel: string): ElementDefinition[] {
  const positions = spiderPositions(trace.nodes.length);
  const base = toElements(trace, lang).map((el) => {
    const i = trace.nodes.findIndex((n) => n.id === el.data.id);
    return i >= 0 ? { ...el, position: positions[i] } : el;
  });
  const prompt = trace.prompt.trim();
  const short = prompt.length > 90 ? `${prompt.slice(0, 90)}…` : prompt;
  const center: ElementDefinition = {
    data: { id: CENTER_ID, label: short ? `${centerLabel}\n${short}` : centerLabel, type: "prompt" },
    position: { x: 0, y: 0 },
    selectable: false,
  };
  const spokes = trace.nodes.map((n) => ({
    data: { id: `s-${n.id}`, source: CENTER_ID, target: n.id, type: "spoke" },
  }));
  return [center, ...spokes, ...base];
}
