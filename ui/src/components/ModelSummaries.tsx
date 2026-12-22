import { type FormEvent, useEffect, useRef, useState } from "react";
import { listModels, summariseSteps } from "../api";
import { type Lang, translator } from "../i18n";
import type { TraceView } from "../types";

/** Rewrite the step summaries with a model in the local Ollama (spec-fase3 H10). */
export function ModelSummaries({ trace, lang, onTrace, onError }: {
  trace: TraceView; lang: Lang; onTrace: (t: TraceView) => void; onError: (msg: string) => void;
}) {
  const t = translator(lang);
  const [model, setModel] = useState("");
  const [models, setModels] = useState<string[]>([]);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const abort = useRef<AbortController | null>(null);
  // Leaving this trace stops the model; the trace then keeps its old summaries.
  useEffect(() => () => abort.current?.abort(), []);
  const byModel = trace.nodes.filter((n) => n.summary_source === "model").length;

  async function loadModels() {
    try {
      const found = await listModels("ollama", "", false);
      setModels(found);
      setModel((m) => m || found[0] || "");
    } catch {
      setModels([]); // the name can still be typed; an error follows on submit
    }
  }

  async function rewrite(name: string | null) {
    const controller = new AbortController();
    abort.current = controller;
    setProgress({ done: 0, total: trace.nodes.length });
    try {
      await summariseSteps(trace.id, name, (e) => {
        if (controller.signal.aborted) return;
        if (e.event === "progress") setProgress(e.data);
        else if (e.event === "trace") onTrace(e.data);
      }, controller.signal);
    } catch (err) {
      if (!controller.signal.aborted) onError((err as Error).message);
    } finally {
      setProgress(null);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void rewrite(model.trim());
  }

  return (
    <details className="model-summaries" onToggle={(e) => e.currentTarget.open && void loadModels()}>
      <summary>
        {t("summaries")}{byModel > 0 && ` (${byModel}/${trace.nodes.length} ${t("summariesDone")})`}
      </summary>
      <p className="note">{t("summariesNote")}</p>
      <form onSubmit={submit}>
        <label className="inline">
          {t("model")}
          <input value={model} onChange={(e) => setModel(e.target.value)} list="summary-models" required />
        </label>
        <datalist id="summary-models">{models.map((m) => <option key={m} value={m} />)}</datalist>
        <button type="submit" disabled={progress !== null || !model.trim()}>{t("summariesButton")}</button>
        {progress && (
          <button type="button" onClick={() => abort.current?.abort()}>{t("stopButton")}</button>
        )}
        {byModel > 0 && !progress && (
          <button type="button" onClick={() => void rewrite(null)}>{t("summariesReset")}</button>
        )}
        {progress && (
          <span role="status">{t("summariesBusy")} {progress.done + 1}/{progress.total}</span>
        )}
      </form>
    </details>
  );
}
