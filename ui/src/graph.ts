import type { ElementDefinition } from "cytoscape";
import type { CSSProperties } from "react";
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

/** CSS variables that colour a step in the list and in the details. */
export const typeStyle = (type: NodeType) =>
  ({ "--fill": NODE_COLORS[type], "--edge": NODE_BORDERS[type] }) as CSSProperties;

export function toElements(trace: TraceView, lang: Lang): ElementDefinition[] {
  const flagged = new Set((trace.signals ?? []).map((s) => s.node_id));
  const nodes = trace.nodes.map((n, i) => ({
    data: {
      id: n.id,
      label: `${i + 1}. ${NODE_LABELS[lang][n.type]}${flags(n.annotations, lang)}${flagged.has(n.id) ? " ⚠" : ""}\n${n.summary}`,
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
export function spiderPositions(count: number, perRing = 12, gap = 240): Point[] {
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

/** A phase is a run of steps; a correction or tangent (a change of course) starts a new one. */
export interface Phase {
  index: number;
  kind: NodeType | "start";
  nodeIds: string[];
}

export function phasesOf(trace: TraceView): Phase[] {
  const phases: Phase[] = [];
  for (const n of trace.nodes) {
    const turn = n.type === "correction" || n.type === "tangent";
    const last = phases[phases.length - 1];
    if (!last || (turn && last.nodeIds.length > 0)) {
      phases.push({ index: phases.length + 1, kind: last ? n.type : "start", nodeIds: [n.id] });
    } else {
      last.nodeIds.push(n.id);
    }
  }
  return phases;
}

export const phaseId = (index: number) => `__phase${index}`;

export function phaseName(phase: Phase, lang: Lang, start: string): string {
  return phase.kind === "start" ? start : NODE_LABELS[lang][phase.kind];
}

/**
 * Replace the steps of collapsed phases by one node per phase, placed at their centre,
 * and reroute edges to it (F6 "inklappen per fase").
 */
export function collapsePhases(
  elements: ElementDefinition[],
  phases: Phase[],
  collapsed: ReadonlySet<number>,
  label: (phase: Phase) => string,
): ElementDefinition[] {
  const owner = new Map<string, string>();
  const groups = phases.filter((p) => collapsed.has(p.index) && p.nodeIds.length > 0);
  for (const p of groups) for (const id of p.nodeIds) owner.set(id, phaseId(p.index));
  if (owner.size === 0) return elements;

  const out: ElementDefinition[] = [];
  const centres = new Map<string, { x: number; y: number; n: number }>();
  const seen = new Set<string>();
  for (const el of elements) {
    const id = el.data.id as string;
    if (el.data.source === undefined) {
      const group = owner.get(id);
      if (!group) { out.push(el); continue; }
      const c = centres.get(group) ?? { x: 0, y: 0, n: 0 };
      centres.set(group, { x: c.x + (el.position?.x ?? 0), y: c.y + (el.position?.y ?? 0), n: c.n + 1 });
      continue;
    }
    const source = owner.get(el.data.source as string) ?? el.data.source;
    const target = owner.get(el.data.target as string) ?? el.data.target;
    const key = `${source}>${target}>${el.data.type}`;
    if (source === target || seen.has(key)) continue;
    seen.add(key);
    out.push({ ...el, data: { ...el.data, id: `${id}~${key}`, source, target } });
  }
  for (const p of groups) {
    const id = phaseId(p.index);
    const c = centres.get(id)!;
    out.push({
      data: { id, label: label(p), type: "phase", color: "#f1f5f9", border: "#334155" },
      position: { x: Math.round(c.x / c.n), y: Math.round(c.y / c.n) },
    });
  }
  // Nodes before edges, as Cytoscape requires.
  return [...out.filter((e) => e.data.source === undefined), ...out.filter((e) => e.data.source !== undefined)];
}
