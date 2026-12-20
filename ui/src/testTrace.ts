import type { TraceView } from "./types";

export const TRACE: TraceView = {
  id: "abc",
  has_raw: true,
  meta: { model: "qwen3:8b", adapter: "import", params: {}, created: "2026-12-20T00:00:00Z",
          disclaimer: "Disclaimer text", remote: false },
  prompt: "17+25?",
  answer: "42",
  nodes: [
    { id: "n1", type: "rephrase", summary: "User wants 17+25", summary_source: "heuristic",
      tokens: null, annotations: [] },
    { id: "n2", type: "correction", summary: "Carry was wrong", summary_source: "heuristic",
      tokens: null, annotations: [] },
    { id: "n3", type: "conclusion", summary: "The answer is 42", summary_source: "model",
      tokens: null, annotations: [] },
  ],
  edges: [
    { source: "n2", target: "n1", type: "corrects" },
    { source: "n3", target: "n2", type: "follows_from" },
  ],
};
