import { type FormEvent, useEffect, useRef, useState } from "react";
import { checkWithModel, forgetCheck, listModels } from "../api";
import { type Lang, translator } from "../i18n";
import { stepNumber } from "../signals";
import type { TraceView } from "../types";

/** Let a model in the local Ollama look for the first wrong step (spec-fouten E10). */
export function ModelCheck({ trace, lang, onTrace, onError }: {
  trace: TraceView; lang: Lang; onTrace: (t: TraceView) => void; onError: (msg: string) => void;
}) {
  const t = translator(lang);
  const [model, setModel] = useState("");
  const [models, setModels] = useState<string[]>([]);
  const [parts, setParts] = useState<number | null>(null); // null: not running
  const abort = useRef<AbortController | null>(null);
  useEffect(() => () => abort.current?.abort(), []); // leaving this trace stops the model
  const check = trace.check;

  async function loadModels() {
    try {
      const found = await listModels("ollama", "", false);
      setModels(found);
      setModel((m) => m || found[0] || "");
    } catch {
      setModels([]); // the name can still be typed; an error follows on submit
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const controller = new AbortController();
    abort.current = controller;
    setParts(0);
    try {
      await checkWithModel(trace.id, model.trim(), (event) => {
        if (controller.signal.aborted) return;
        if (event.event === "progress") setParts(event.data.parts);
        else if (event.event === "trace") onTrace(event.data);
        else onError(event.data.message);
      }, controller.signal);
    } catch (err) {
      if (!controller.signal.aborted) onError((err as Error).message);
    } finally {
      setParts(null);
    }
  }

  async function forget() {
    try {
      onTrace(await forgetCheck(trace.id));
    } catch (err) {
      onError((err as Error).message);
    }
  }

  return (
    <details className="model-summaries" onToggle={(e) => e.currentTarget.open && void loadModels()}>
      <summary>{t("modelCheck")}{check && ` (${check.model})`}</summary>
      {check && (
        <p>
          {check.step
            ? `${t("modelCheckFound")} ${stepNumber(trace, check.step)}: ${check.reason}`
            : t("modelCheckClean")}{" "}
          <button type="button" className="link" onClick={() => void forget()}>{t("modelCheckForget")}</button>
        </p>
      )}
      <p className="note">{t("modelCheckNote")}</p>
      <form onSubmit={(e) => void submit(e)}>
        <label className="inline">
          {t("model")}
          <input value={model} onChange={(e) => setModel(e.target.value)} list="check-models" required />
        </label>
        <datalist id="check-models">{models.map((m) => <option key={m} value={m} />)}</datalist>
        <button type="submit" disabled={parts !== null || !model.trim()}>{t("modelCheckButton")}</button>
        {parts !== null && (
          <button type="button" onClick={() => abort.current?.abort()}>{t("stopButton")}</button>
        )}
        {/* The count is hidden from screen readers: it would be read out again and again. */}
        {parts !== null && (
          <span role="status">{t("modelCheckBusy")} <span aria-hidden="true">({parts})</span></span>
        )}
      </form>
    </details>
  );
}
