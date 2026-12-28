import type {
  Annotation, InternalGraphView, InternalsModels, NodeType, TraceView,
} from "./types";

export type ExportFormat = "analysis" | "json" | "csv" | "graphml" | "markdown" | "pdf";

export interface RunParams {
  adapter: "ollama" | "openai";
  model: string;
  prompt: string;
  base_url?: string;
  think?: boolean | "low" | "medium" | "high";
  allow_remote?: boolean;
  api_key?: string;
}

export type StreamEvent =
  | { event: "thinking" | "answer"; data: { text: string } }
  | { event: "trace"; data: TraceView }
  | { event: "error"; data: { message: string } };

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

const JSON_HEADERS = { "Content-Type": "application/json" };

export async function importTrace(text: string, prompt: string): Promise<TraceView> {
  return json(await fetch("/api/import", {
    method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ text, prompt }),
  }));
}

export interface TraceSummary {
  id: string; model: string; prompt: string; steps: number; created: string;
}

export async function listTraces(): Promise<TraceSummary[]> {
  return json(await fetch("/api/traces"));
}

export async function getTrace(id: string): Promise<TraceView> {
  return json(await fetch(`/api/traces/${encodeURIComponent(id)}`));
}

export interface AnswerComparison {
  groups: { outcome: string; trace_ids: string[] }[];
  unclear: string[];
}

/** H11: do several runs of one question reach the same outcome? */
export async function compareAnswers(ids: string[]): Promise<AnswerComparison> {
  return json(await fetch("/api/compare-answers", {
    method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ trace_ids: ids }),
  }));
}

export async function deleteTrace(id: string): Promise<void> {
  await json(await fetch(`/api/traces/${encodeURIComponent(id)}`, {
    method: "DELETE", headers: JSON_HEADERS,
  }));
}

export async function listModels(adapter: string, baseUrl: string, allowRemote: boolean) {
  const q = new URLSearchParams({ adapter, allow_remote: String(allowRemote) });
  if (baseUrl) q.set("base_url", baseUrl);
  return json<string[]>(await fetch(`/api/models?${q}`));
}

export function exportUrl(
  traceId: string, format: ExportFormat, includeRaw = false,
): string {
  const raw = includeRaw ? "&include_raw=true" : "";
  return `/api/traces/${encodeURIComponent(traceId)}/export?format=${format}${raw}`;
}

/** T6: all traces of this session as test results, with raw text also as training data. */
export const datasetUrl = (includeRaw: boolean) => `/api/dataset${includeRaw ? "?include_raw=true" : ""}`;

const nodeUrl = (traceId: string, nodeId: string) =>
  `/api/traces/${encodeURIComponent(traceId)}/nodes/${encodeURIComponent(nodeId)}`;

export async function patchNode(
  traceId: string, nodeId: string, patch: { type?: NodeType; annotations?: Annotation[] },
): Promise<TraceView> {
  return json(await fetch(nodeUrl(traceId, nodeId), {
    method: "PATCH", headers: JSON_HEADERS, body: JSON.stringify(patch),
  }));
}

const reviewUrl = (traceId: string) => `/api/traces/${encodeURIComponent(traceId)}/review`;

/** K1: approve or reject an analysis. */
export async function setReview(
  traceId: string, review: { verdict: "approved" | "rejected"; reviewer: string; remark: string },
): Promise<TraceView> {
  return json(await fetch(reviewUrl(traceId), {
    method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(review),
  }));
}

export async function withdrawReview(traceId: string): Promise<TraceView> {
  return json(await fetch(reviewUrl(traceId), { method: "DELETE", headers: JSON_HEADERS }));
}

export type SummaryEvent =
  | { event: "progress"; data: { done: number; total: number } }
  | { event: "trace"; data: TraceView };

/** H10: summaries by a model in the local Ollama; null restores the default ones. */
export async function summariseSteps(
  traceId: string, model: string | null, onEvent: (e: SummaryEvent) => void, signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`/api/traces/${encodeURIComponent(traceId)}/summaries`, {
    method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ model }), signal,
  });
  await readEvents(res, (e) => onEvent(e as SummaryEvent));
}

export type CheckEvent =
  | { event: "progress"; data: { parts: number } }
  | { event: "trace"; data: TraceView }
  | { event: "error"; data: { message: string } };

const checkUrl = (traceId: string) => `/api/traces/${encodeURIComponent(traceId)}/check`;

/** E10: a model in the local Ollama looks for the first wrong step. */
export async function checkWithModel(
  traceId: string, model: string, onEvent: (e: CheckEvent) => void, signal: AbortSignal,
): Promise<void> {
  const res = await fetch(checkUrl(traceId), {
    method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ model }), signal,
  });
  await readEvents(res, (e) => onEvent(e as CheckEvent));
}

export async function forgetCheck(traceId: string): Promise<TraceView> {
  return json(await fetch(checkUrl(traceId), { method: "DELETE", headers: JSON_HEADERS }));
}

async function readEvents(res: Response, onEvent: (e: unknown) => void): Promise<void> {
  if (!res.ok || !res.body) {
    await json(res);
    return;
  }
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const parsed = parseSSE(buffer + value);
    buffer = parsed.rest;
    parsed.events.forEach(onEvent);
  }
}

/** Raw reasoning for one step. Only call after the user confirmed the warning (spec N3). */
export async function fetchRawText(traceId: string, nodeId: string): Promise<string> {
  const body = await json<{ text: string }>(await fetch(`${nodeUrl(traceId, nodeId)}/raw?confirm=true`));
  return body.text;
}

/** Parse a chunk of Server-Sent Events text. Returns complete events and the unparsed rest. */
export function parseSSE(buffer: string): { events: StreamEvent[]; rest: string } {
  const events: StreamEvent[] = [];
  const blocks = buffer.split("\n\n");
  const rest = blocks.pop() ?? "";
  for (const block of blocks) {
    let event = "message";
    const data: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (data.length) events.push({ event, data: JSON.parse(data.join("\n")) } as StreamEvent);
  }
  return { events, rest };
}

async function streamTrace(
  url: string, body: unknown, onEvent: (e: StreamEvent) => void, signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(url, {
    method: "POST", headers: JSON_HEADERS, body: JSON.stringify(body), signal,
  });
  await readEvents(res, (e) => onEvent(e as StreamEvent));
}

export const runModel = (
  params: RunParams, onEvent: (e: StreamEvent) => void, signal?: AbortSignal,
) => streamTrace("/api/run", params, onEvent, signal);

/** J4, J5: a local model reasons on from a step, with ``text`` instead of that step if given. */
export const branchFromStep = (
  traceId: string, params: { node_id: string; model: string; text: string },
  onEvent: (e: StreamEvent) => void, signal?: AbortSignal,
) => streamTrace(`/api/traces/${encodeURIComponent(traceId)}/branch`, params, onEvent, signal);

/** Read a circuit-tracer JSON graph; the server refuses pickle/.pt files (spec-fase2 M3). */
export async function importGraph(
  text: string, filename: string, traceId?: string,
): Promise<InternalGraphView & { trace?: TraceView }> {
  return json(await fetch("/api/internals/import", {
    method: "POST", headers: JSON_HEADERS,
    body: JSON.stringify({ text, filename, trace_id: traceId ?? null }),
  }));
}

export function graphExportUrl(graphId: string, format: "json" | "csv" | "graphml"): string {
  return `/api/internals/graphs/${encodeURIComponent(graphId)}/export?format=${format}`;
}

export async function internalsModels(): Promise<InternalsModels> {
  return json(await fetch("/api/internals/models"));
}

export type RunGraphEvent =
  | { event: "stage"; data: { stage: string } }
  | { event: "graph"; data: InternalGraphView }
  | { event: "error"; data: { message: string } };

/** Local attribution (spec-fase2 G2). Aborting the signal cancels the run on the server. */
export async function runAttribution(
  params: { model_id: string; prompt: string; target?: string; confirm_download: boolean },
  onEvent: (e: RunGraphEvent) => void, signal?: AbortSignal,
): Promise<void> {
  const res = await fetch("/api/internals/run", {
    method: "POST", headers: JSON_HEADERS, body: JSON.stringify(params), signal,
  });
  if (!res.ok || !res.body) {
    await json(res);
    return;
  }
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const parsed = parseSSE(buffer + value);
    buffer = parsed.rest;
    parsed.events.forEach((e) => onEvent(e as unknown as RunGraphEvent));
  }
}

export type InfluenceEvent =
  | { event: "stage"; data: { stage: string } }
  | { event: "influence"; data: { trace: TraceView; node_id: string; graph_id: string } }
  | { event: "error"; data: { message: string } };

/** Step influence (spec-fase2 G5). Aborting the signal cancels the run. */
export async function runStepInfluence(
  params: { trace_id: string; node_id: string; model_id: string; confirm_download: boolean },
  onEvent: (e: InfluenceEvent) => void, signal?: AbortSignal,
): Promise<void> {
  const res = await fetch("/api/internals/step-influence", {
    method: "POST", headers: JSON_HEADERS, body: JSON.stringify(params), signal,
  });
  if (!res.ok || !res.body) {
    await json(res);
    return;
  }
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const parsed = parseSSE(buffer + value);
    buffer = parsed.rest;
    parsed.events.forEach((e) => onEvent(e as unknown as InfluenceEvent));
  }
}

/** G7: Neuronpedia labels. Only call after the user agreed; sends model, layer and index only. */
export async function fetchLabels(
  graphId: string, modelId: string,
): Promise<InternalGraphView & { labelled: number }> {
  return json(await fetch(`/api/internals/graphs/${encodeURIComponent(graphId)}/labels`, {
    method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ model_id: modelId, consent: true }),
  }));
}
