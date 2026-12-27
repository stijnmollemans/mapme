import type { ElementDefinition } from "cytoscape";
import type { CSSProperties } from "react";
import type { Lang } from "./i18n";
import { LABEL_NAMES, NODE_LABELS, translator } from "./i18n";
import type { NodeType, TraceEdge, TraceNode, TraceView } from "./types";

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
  message: "#e0e7ff",
  tool_call: "#cffafe",
  tool_result: "#ffedd5",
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
  message: "#4338ca",
  tool_call: "#0e7490",
  tool_result: "#c2410c",
};

/** CSS variables that colour a step in the list and in the details. */
export const typeStyle = (type: NodeType) =>
  ({ "--fill": NODE_COLORS[type], "--edge": NODE_BORDERS[type] }) as CSSProperties;

/** Only an agent run has turns. */
export const isAgentRun = (trace: TraceView) => trace.nodes.some((n) => n.turn !== undefined);

/** The type of a step, with the tool or the writer of a message in an agent run. */
export function typeName(n: TraceNode, lang: Lang): string {
  const extra = n.tool?.name ?? (n.role && translator(lang)(`role_${n.role}`));
  return NODE_LABELS[lang][n.type] + (extra ? ` · ${extra}` : "");
}

export function toElements(trace: TraceView, lang: Lang): ElementDefinition[] {
  const flagged = new Set((trace.signals ?? []).map((s) => s.node_id));
  const nodes = trace.nodes.map((n, i) => ({
    data: {
      id: n.id,
      label: `${i + 1}. ${typeName(n, lang)}${flags(n.annotations, lang)}${flagged.has(n.id) ? " ⚠" : ""}\n${n.summary}`,
      type: n.type,
      color: NODE_COLORS[n.type],
      border: NODE_BORDERS[n.type],
    },
  }));
  const edges = trace.edges.map((e, i) => ({
    // Draw in reading order: from the earlier step (target) to the later one (source).
    data: { id: `e${i}`, source: e.target, target: e.source, type: e.type, basis: e.basis ?? "" },
  }));
  return [...nodes, ...edges];
}

export function relationsOf(trace: TraceView, nodeId: string) {
  return trace.edges
    .filter((e) => e.source === nodeId || e.target === nodeId)
    .map((e) => ({ ...e, outgoing: e.source === nodeId }));
}

const PROVEN = new Set<TraceEdge["basis"]>(["figure", "name", "reference"]);

/** Every earlier step that a step builds on, directly or through others, in reading order (V6). */
export function trailOf(trace: TraceView, nodeId: string): string[] {
  const sources = new Map<string, string[]>();
  for (const e of trace.edges) {
    if (PROVEN.has(e.basis)) sources.set(e.source, [...(sources.get(e.source) ?? []), e.target]);
  }
  const found = new Set([nodeId]);
  for (const id of found) for (const next of sources.get(id) ?? []) found.add(next); // grows as it goes
  found.delete(nodeId);
  return trace.nodes.map((n) => n.id).filter((id) => found.has(id));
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
  const place = new Map(trace.nodes.map((n, i) => [n.id, positions[i]!]));
  const bent = base.map((el) => el.data.source === undefined ? el
    : { ...el, data: { ...el.data, bend: bendAround(place.get(el.data.source)!, place.get(el.data.target)!) } });
  return [center, ...spokes, ...bent];
}

/**
 * How far a link bows out. A link that would run behind the question in the centre looks like a
 * link to the question, so it goes around it. The curve passes at half the distance of its
 * control point; positive is to the left of the direction of travel on screen.
 */
export function bendAround(from: Point, to: Point, clearance = 140, bow = 60): number {
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  const length = Math.hypot(dx, dy);
  if (!length) return -bow;
  const along = -(from.x * dx + from.y * dy) / length; // foot of the centre on the line
  if (along <= 0 || along >= length) return -bow;
  const side = (from.x * -dy + from.y * dx) / length; // where the line passes the centre
  if (Math.abs(side) >= clearance) return -bow;
  return Math.round((side < 0 ? -1 : 1) * 2 * (clearance - Math.abs(side)) + (side < 0 ? -bow : bow));
}

export type GraphLayout = "spider" | "links";

/**
 * Rows by what a step builds on: a step stands below its sources, and steps that do not build on
 * each other stand side by side. A step without a link starts its own column when a later step
 * builds on it, and otherwise just follows the previous one.
 */
export function linkPositions(trace: TraceView, width = 250, height = 180): Point[] {
  const index = new Map(trace.nodes.map((n, i) => [n.id, i]));
  const sources = trace.nodes.map((): number[] => []);
  const after = new Map<number, number>();
  const used = new Set<number>();
  for (const e of trace.edges) {
    const [from, to] = [index.get(e.source)!, index.get(e.target)!];
    if (to >= from) continue; // an imported file can point anywhere
    if (e.basis === "order") after.set(from, to);
    else { sources[from]!.push(to); used.add(to); }
  }
  const taken = new Set<string>();
  const cells: { row: number; column: number }[] = [];
  trace.nodes.forEach((_, i) => {
    const above = sources[i]!.length ? sources[i]! : after.has(i) && !used.has(i) ? [after.get(i)!] : [];
    const row = above.length ? 1 + Math.max(...above.map((s) => cells[s]!.row)) : 0;
    let column = above.length ? Math.min(...above.map((s) => cells[s]!.column)) : 0;
    while (taken.has(`${row},${column}`)) column++;
    taken.add(`${row},${column}`);
    cells.push({ row, column });
  });
  return cells.map(({ row, column }) => ({ x: column * width, y: row * height }));
}

/** Elements for the diagram of links: the question on top, linked to the steps that start a column. */
export function toLinkElements(trace: TraceView, lang: Lang, centerLabel: string): ElementDefinition[] {
  const positions = linkPositions(trace);
  const place = new Map(trace.nodes.map((n, i) => [n.id, positions[i]!]));
  const last = Math.max(0, ...positions.filter((p) => p.y === 0).map((p) => p.x));
  return toSpiderElements(trace, lang, centerLabel)
    .filter((el) => el.data.type !== "spoke" || place.get(el.data.target)!.y === 0)
    .map((el) => {
      if (el.data.id === CENTER_ID) return { ...el, position: { x: last / 2, y: -230 } };
      if (el.data.source === undefined) return { ...el, position: place.get(el.data.id!)! };
      const [a, b] = [place.get(el.data.source), place.get(el.data.target)];
      // A link down the same column goes around the steps in between.
      const skips = a && b && a.x === b.x && Math.abs(b.y - a.y) > 200;
      return { ...el, data: { ...el.data, bend: skips ? 250 : 0 } };
    });
}

/**
 * A phase is a run of steps; a correction or tangent (a change of course) starts a new one.
 * In an agent run every turn is a phase.
 */
export interface Phase {
  index: number;
  kind: NodeType | "start" | "turn";
  nodeIds: string[];
}

export function phasesOf(trace: TraceView): Phase[] {
  const phases: Phase[] = [];
  if (isAgentRun(trace)) {
    for (const n of trace.nodes) {
      const index = n.turn ?? 1;
      const last = phases[phases.length - 1];
      if (last?.index === index) last.nodeIds.push(n.id);
      else phases.push({ index, kind: "turn", nodeIds: [n.id] });
    }
    return phases;
  }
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

export function phaseTitle(phase: Phase, lang: Lang): string {
  const t = translator(lang);
  if (phase.kind === "turn") return `${t("turn")} ${phase.index}`;
  const name = phase.kind === "start" ? t("phaseStart") : NODE_LABELS[lang][phase.kind];
  return `${t("phase")} ${phase.index} · ${name}`;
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
