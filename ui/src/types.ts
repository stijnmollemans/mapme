export type NodeType =
  | "rephrase" | "assumption" | "derivation" | "check" | "correction" | "tangent" | "conclusion"
  | AgentType;
/** Only in agent runs (spec-agents A3); a user cannot turn a step into one of these. */
export type AgentType = "message" | "tool_call" | "tool_result";
export type EdgeType = "follows_from" | "corrects" | "rejects" | "alternative_to" | "refers_to"
  | "result_of";

export interface Annotation { text: string; label: "error" | "crucial" | "doubtful" | null }
export interface TraceNode {
  id: string;
  type: NodeType;
  summary: string;
  summary_source: "heuristic" | "model";
  tokens: number | null;
  annotations: Annotation[];
  /** Start of the step as a share of the reasoning (0-1); absent without raw text. */
  position?: number;
  tokens_estimate?: number;
  /** Only in agent runs: turn of the model, writer of a message, and the tool of a call or result. */
  turn?: number;
  role?: "user" | "system" | "assistant";
  tool?: { name: string; error: boolean };
}
/** A step worth a second look (spec-fase3 H1-H3). */
export interface Signal {
  kind: "arithmetic" | "answer_mismatch" | "revised" | "repeated" | "open_doubt" | "no_answer"
    | "unsourced" | "comparison" | "equation" | "misquoted" | "tool_error" | "no_result"
    | "model_doubt";
  /** null: the signal is about the answer, not about a step (H9). */
  node_id: string | null;
  related: string | null;
  expression: string | null;
  expected: string | null;
  count: number | null;
  /** Only model_doubt: what the model says is wrong, and which model. */
  reason?: string;
  model?: string;
}
/** Where a figure in the answer comes from (spec-fase4 J1). */
export type FigureOrigin =
  | "question" | "calculated" | "answer_calculated" | "miscalculated" | "tainted" | "tool" | "stated"
  | "answer";
export interface Figure { value: string; origin: FigureOrigin; node_id: string | null }
/** A person's judgement of the whole analysis (spec-fase5 K1). */
export interface Review {
  verdict: "approved" | "rejected"; reviewer: string; remark: string; date: string; outdated: boolean;
}
/** Why a relation is there (spec-verbanden V5). "order": no link found, it only comes after. */
export type Basis = "figure" | "name" | "reference" | "wording" | "order";
/** Opinion of a local model on the reasoning; step null: it found no wrong step (spec-fouten E10). */
export interface ModelCheck {
  model: string; step: string | null; kind: string | null; reason: string; date: string;
}
export interface TraceEdge {
  source: string; target: string; type: EdgeType;
  /** Absent when the raw text is missing or the relation comes from an older version. */
  basis?: Basis;
  /** Figures or names in both steps, when they are visible without the raw text (N3). */
  on?: string[];
}
export interface TraceView {
  id: string;
  has_raw: boolean;
  meta: { model: string; adapter: string; params: Record<string, unknown>; created: string;
          disclaimer: string; remote: boolean };
  prompt: string;
  answer: string;
  nodes: TraceNode[];
  edges: TraceEdge[];
  signals?: Signal[];
  /** False when only the summaries could be checked (import without raw text). */
  signals_complete?: boolean;
  /** Absent when the raw text is missing. ``unused``: figures of the question that never come back. */
  figures?: { answer: Figure[]; unused: string[] };
  review?: Review;
  check?: ModelCheck;
  /** Only right after an import of a text with several runs: this trace is the first. */
  series?: { opened: number; failed: number };
  /** mapme.trace/2 (spec-fase2 §5); token text is hidden by the server (N3). */
  internals?: {
    graphs: unknown[];
    step_influence: Record<string, StepShare[]>;
    /** Absent when no step was left out: the shares then have the old weighting (spec-fase6 L5). */
    step_effects?: Record<string, StepEffect>;
  };
}
export interface StepShare { step: string; share: number }
/** Probability of the explained token, with every step and without each one (spec-fase6 L2). */
export interface StepEffect { probability: number; without: Record<string, number> }

/** Attribution graph in the circuit-tracer JSON format (spec-fase2 G1, G4). */
export type FeatureType =
  | "cross layer transcoder" | "mlp reconstruction error" | "embedding" | "logit";
export interface AttrNode {
  node_id: string;
  feature: number;
  layer: string;
  ctx_idx: number;
  feature_type: FeatureType;
  token_prob: number;
  is_target_logit: boolean;
  clerp: string;
  influence: number | null;
  activation: number | null;
}
export interface AttrLink { source: string; target: string; weight: number }
export interface AttributionGraph {
  metadata: { slug: string; scan: string; transcoder_list: string[]; prompt_tokens: string[];
              prompt: string; node_threshold: number | null };
  nodes: AttrNode[];
  links: AttrLink[];
}
export interface InternalGraphView {
  id: string;
  target: { token: string; position: number; step_id: string | null };
  unexplained: number | null;
  layers: string[];
  disclaimer: string;
  graph: AttributionGraph;
}

export interface SupportedModel {
  id: string;
  hf_model: string;
  label: string;
  params_b: number;
  license: string;
  default: boolean;
  notes: string[];
  model_url: string;
  weights_gb: number;
  min_memory_gb: number;
  labels_available?: boolean;
  transcoders: { ref: string; kind: string; license: string | null; url: string };
}
export interface InternalsModels {
  extra_installed: boolean;
  install_hint: string;
  models: SupportedModel[];
}
