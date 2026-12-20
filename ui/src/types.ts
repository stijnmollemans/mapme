export type NodeType =
  | "rephrase" | "assumption" | "derivation" | "check" | "correction" | "tangent" | "conclusion";
export type EdgeType = "follows_from" | "corrects" | "rejects" | "alternative_to" | "refers_to";

export interface Annotation { text: string; label: "error" | "crucial" | "doubtful" | null }
export interface TraceNode {
  id: string;
  type: NodeType;
  summary: string;
  summary_source: "heuristic" | "model";
  tokens: number | null;
  annotations: Annotation[];
}
export interface TraceEdge { source: string; target: string; type: EdgeType }
export interface TraceView {
  id: string;
  has_raw: boolean;
  meta: { model: string; adapter: string; params: Record<string, unknown>; created: string;
          disclaimer: string; remote: boolean };
  prompt: string;
  answer: string;
  nodes: TraceNode[];
  edges: TraceEdge[];
}
