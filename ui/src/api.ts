import type { TraceView } from "./types";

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

export async function listModels(adapter: string, baseUrl: string, allowRemote: boolean) {
  const q = new URLSearchParams({ adapter, allow_remote: String(allowRemote) });
  if (baseUrl) q.set("base_url", baseUrl);
  return json<string[]>(await fetch(`/api/models?${q}`));
}

export function exportUrl(traceId: string, format: "json" | "csv" | "graphml"): string {
  return `/api/traces/${encodeURIComponent(traceId)}/export?format=${format}`;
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

export async function runModel(
  params: RunParams, onEvent: (e: StreamEvent) => void, signal?: AbortSignal,
): Promise<void> {
  const res = await fetch("/api/run", {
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
    parsed.events.forEach(onEvent);
  }
}
