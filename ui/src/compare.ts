import type { NodeType, TraceView } from "./types";

export const NODE_TYPES: NodeType[] = [
  "rephrase", "assumption", "derivation", "check", "correction", "tangent", "conclusion",
  "message", "tool_call", "tool_result",
];

/** These come from the conversation itself, so a user cannot change them. */
export const AGENT_TYPES: NodeType[] = ["message", "tool_call", "tool_result"];

export interface TraceStats {
  steps: number;
  byType: Record<NodeType, number>;
  annotated: number;
  hasConclusion: boolean;
}

export function traceStats(t: TraceView): TraceStats {
  const byType = Object.fromEntries(NODE_TYPES.map((k) => [k, 0])) as Record<NodeType, number>;
  for (const n of t.nodes) byType[n.type] += 1;
  return {
    steps: t.nodes.length,
    byType,
    annotated: t.nodes.filter((n) => n.annotations.length > 0).length,
    hasConclusion: byType.conclusion > 0,
  };
}

export interface Comparison {
  samePrompt: boolean;
  left: TraceStats;
  right: TraceStats;
  /** Node types that occur in at least one trace, with counts left and right. */
  rows: { type: NodeType; left: number; right: number }[];
}

const norm = (s: string) => s.trim().replace(/\s+/g, " ").toLowerCase();

export function compareTraces(a: TraceView, b: TraceView): Comparison {
  const left = traceStats(a);
  const right = traceStats(b);
  return {
    samePrompt: norm(a.prompt) === norm(b.prompt),
    left,
    right,
    rows: NODE_TYPES.filter((k) => left.byType[k] + right.byType[k] > 0)
      .map((type) => ({ type, left: left.byType[type], right: right.byType[type] })),
  };
}

export interface BranchInfo { from: string; step: number; mode: "replace" | "again" }

/** Set when a trace is a variant that started halfway another trace (spec-fase4 J4, J5). */
export function branchOf(t: TraceView): BranchInfo | null {
  const b = t.meta.params.branch as Partial<BranchInfo> | undefined;
  return typeof b?.from === "string" && typeof b.step === "number" ? (b as BranchInfo) : null;
}

/** Other runs of the same question by the same model, oldest first (H11). */
export function sameQuestion(history: TraceView[], t: TraceView): TraceView[] {
  if (!norm(t.prompt) || branchOf(t)) return []; // a variant did not start from the question alone
  return history.filter((h) => !branchOf(h) && norm(h.prompt) === norm(t.prompt) && h.meta.model === t.meta.model);
}

/** Short label to pick a trace from the session history. */
export function traceLabel(t: TraceView, index: number): string {
  const model = t.meta.model && t.meta.model !== "unknown" ? t.meta.model : t.meta.adapter;
  const prompt = t.prompt ? ` · ${t.prompt.length > 40 ? `${t.prompt.slice(0, 40)}…` : t.prompt}` : "";
  return `#${index + 1} ${model}${prompt} (${t.nodes.length})`;
}

/** Keep the most recent traces, newest last; an updated trace replaces its older version.
 *  ``keep`` is the open trace, which stays when its variants fill the list. */
export function remember(history: TraceView[], t: TraceView, limit = 10, keep?: string): TraceView[] {
  const i = history.findIndex((h) => h.id === t.id);
  if (i >= 0) return history.map((h, j) => (j === i ? t : h));
  const all = [...history, t];
  while (all.length > limit) all.splice(all[0]!.id === keep ? 1 : 0, 1);
  return all;
}
