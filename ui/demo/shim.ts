/** Answers the /api calls of the UI from results that the Python core computed beforehand. */
import type { InternalGraphView, InternalsModels, TraceView } from "../src/types";
import data from "./data.json";

interface Sample {
  label: string;
  prompt: string;
  text: string;
  outcome: string | null;
  view: TraceView;
  raw: Record<string, string>;
  exports: Record<string, string>;
}
interface GraphSample {
  name: string;
  label: string;
  text: string;
  view: InternalGraphView;
  exports: Record<string, string>;
}
export const DATA = data as unknown as {
  built: string; samples: Sample[]; graphs: GraphSample[]; models: InternalsModels;
};

const traces = new Map<string, { sample: Sample; view: TraceView }>();
let next = 0;
let replays = 0;
const pause = (ms: number) => new Promise((ok) => setTimeout(ok, ms));
const reply = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const refuse = (detail: string, status = 422) => reply({ detail }, status);

function open(sample: Sample, change: Partial<TraceView> = {}): TraceView {
  const view = { ...structuredClone(sample.view), ...change, id: `demo${++next}` };
  traces.set(view.id, { sample, view });
  return view;
}

function replay(sample: Sample, model: string, signal?: AbortSignal | null): Response {
  const [, thinking = "", answer = ""] = /<think>([\s\S]*?)<\/think>([\s\S]*)/.exec(sample.text) ?? [];
  const encode = (event: string, body: unknown) =>
    new TextEncoder().encode(`event: ${event}\ndata: ${JSON.stringify(body)}\n\n`);
  return new Response(new ReadableStream({
    async start(out) {
      if (signal?.aborted) return out.error(signal.reason);
      signal?.addEventListener("abort", () => out.error(signal.reason), { once: true });
      for (const [event, text] of [["thinking", thinking], ["answer", answer.trim()]] as const) {
        for (const part of text.match(/[\s\S]{1,24}/g) ?? []) {
          if (signal?.aborted) return;
          out.enqueue(encode(event, { text: part }));
          await pause(25);
        }
      }
      if (signal?.aborted) return;
      out.enqueue(encode("trace", open(sample, { meta: { ...sample.view.meta, adapter: "ollama", model } })));
      out.close();
    },
  }));
}

const realFetch = window.fetch.bind(window);
window.fetch = async (input, init) => {
  const url = new URL(input instanceof Request ? input.url : String(input), location.href);
  if (!url.pathname.startsWith("/api/")) return realFetch(input, init);
  const path = decodeURIComponent(url.pathname);
  const method = init?.method ?? "GET";
  const body = init?.body ? JSON.parse(String(init.body)) : {};
  await pause(100);

  if (path === "/api/import") {
    const sample = DATA.samples.find((s) => s.text.trim() === body.text.trim());
    return sample ? reply(open(sample, { prompt: body.prompt || sample.prompt }))
      : refuse("Demo: alleen de voorbeelden bovenaan werken hier. Installeer MapMe voor eigen teksten.");
  }
  if (path === "/api/run") {
    // Two real runs of one question, so that several runs can disagree as they did for real.
    const real = DATA.samples.filter((s) => s.label.includes("DeepSeek-R1-1.5B"));
    return replay(real[++replays % 3 === 2 ? 1 : 0]!, body.model, init?.signal);
  }
  if (path === "/api/compare-answers") {
    const groups = new Map<string, string[]>();
    const unclear: string[] = [];
    for (const id of body.trace_ids as string[]) {
      const outcome = traces.get(id)?.sample.outcome;
      if (outcome) groups.set(outcome, [...(groups.get(outcome) ?? []), id]);
      else unclear.push(id);
    }
    return reply({
      groups: [...groups].map(([outcome, trace_ids]) => ({ outcome, trace_ids }))
        .sort((a, b) => b.trace_ids.length - a.trace_ids.length),
      unclear,
    });
  }
  if (path === "/api/traces")
    return reply([...traces.values()].reverse().map(({ view: v }) => ({
      id: v.id, model: v.meta.model, prompt: v.prompt, steps: v.nodes.length, created: v.meta.created })));

  const reviewed = /^\/api\/traces\/([^/]+)\/review$/.exec(path);
  if (reviewed) {
    const found = traces.get(reviewed[1]!);
    if (!found) return refuse("trace not found", 404);
    if (method === "DELETE") delete found.view.review;
    else found.view.review = { ...body, date: new Date().toISOString(), outdated: false };
    return reply(structuredClone(found.view));
  }

  const trace = /^\/api\/traces\/([^/]+)(?:\/nodes\/([^/]+)(\/raw)?)?$/.exec(path);
  if (trace) {
    const [, id = "", nodeId = "", raw] = trace;
    const found = traces.get(id);
    if (!found) return refuse("trace not found", 404);
    if (method === "DELETE") return reply({ deleted: traces.delete(id) && id });
    if (raw) return reply({ text: found.sample.raw[nodeId] });
    const node = found.view.nodes.find((n) => n.id === nodeId);
    if (node && method === "PATCH") {
      Object.assign(node, body);
      if (found.view.review) found.view.review.outdated = true;
    }
    return reply(structuredClone(found.view));
  }

  if (path === "/api/internals/models") return reply(DATA.models);
  if (path === "/api/internals/import") {
    if (/\.(pt|pth|pkl|pickle|bin|ckpt|npy|npz)$/i.test(body.filename ?? ""))
      return refuse("Dit bestandstype wordt geweigerd: het kan code uitvoeren bij het laden.");
    const graph = DATA.graphs.find((g) => g.text.trim() === body.text.trim());
    return graph ? reply(graph.view) : refuse("Demo: alleen de voorbeeldgrafen bovenaan werken hier.");
  }
  return refuse("Dit kan alleen in de lokale app, niet in de demo.", 404);
};

/** Downloads are blocked in the demo page, so an export opens in a dialog. */
export function findExport(href: string): { title: string; text: string } | null {
  const url = new URL(href, location.href);
  const format = url.searchParams.get("format") ?? "";
  const raw = url.searchParams.get("include_raw") === "true";
  if (url.pathname === "/api/dataset")
    return { title: "ZIP", text: "Testresultaten en trainingsdata downloaden kan alleen in de lokale app." };
  const [, kind, id] = /^\/api\/(traces|internals\/graphs)\/([^/]+)\/export$/.exec(url.pathname) ?? [];
  if (!kind || !id) return null;
  if (format === "pdf")
    return { title: "PDF", text: "Een PDF downloaden kan alleen in de lokale app. De inhoud is gelijk aan het Markdown-rapport." };
  const key = decodeURIComponent(id);
  const text = kind === "traces" ? traces.get(key)?.sample.exports[`${format}:${raw ? 1 : 0}`]
    : DATA.graphs.find((g) => g.view.id === key)?.exports[format];
  return text === undefined ? null : { title: format, text };
}
