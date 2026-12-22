import { type FormEvent, useEffect, useRef, useState } from "react";
import { type AnswerComparison, branchFromStep, compareAnswers, listModels } from "../api";
import { branchOf } from "../compare";
import { type Lang, translator } from "../i18n";
import type { TraceView } from "../types";

/** What if this step were different? A local model reasons on from here (spec-fase4 J4-J6). */
export function BranchPanel({ trace, nodeId, history, lang, onVariant, onOpen, onError }: {
  trace: TraceView; nodeId: string; history: TraceView[]; lang: Lang;
  onVariant: (t: TraceView) => void; onOpen: (t: TraceView) => void; onError: (msg: string) => void;
}) {
  const t = translator(lang);
  const step = trace.nodes.findIndex((n) => n.id === nodeId) + 1;
  const [text, setText] = useState("");
  const [model, setModel] = useState(trace.meta.adapter === "ollama" ? trace.meta.model : "");
  const [models, setModels] = useState<string[]>([]);
  const [runs, setRuns] = useState(1);
  const [busy, setBusy] = useState<{ step: number; run: number; of: number; chars: number } | null>(null);
  const [result, setResult] = useState<{ ids: string; data: AnswerComparison } | null>(null);
  const abort = useRef<AbortController | null>(null);
  useEffect(() => () => abort.current?.abort(), []);
  useEffect(() => setText(""), [nodeId]); // a correction belongs to one step

  const variants = history.filter((h) => {
    const b = branchOf(h);
    return b?.from === trace.id && b.step === step;
  });
  const ids = [trace.id, ...variants.map((v) => v.id)].join(",");
  useEffect(() => {
    if (!ids.includes(",")) return;
    let current = true;
    compareAnswers(ids.split(","))
      .then((data) => { if (current) setResult({ ids, data }); })
      .catch(() => { if (current) setResult(null); }); // e.g. a variant was erased meanwhile
    return () => { current = false; };
  }, [ids]);
  const groups = result?.ids === ids ? result.data.groups : [];
  const groupOf = (id: string) => groups.find((g) => g.trace_ids.includes(id));
  const original = groupOf(trace.id);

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
    let failed = false;
    try {
      for (let run = 1; run <= runs && !failed && !controller.signal.aborted; run += 1) {
        setBusy({ step, run, of: runs, chars: 0 });
        await branchFromStep(trace.id, { node_id: nodeId, model: model.trim(), text: text.trim() }, (ev) => {
          if (controller.signal.aborted) return;
          if (ev.event === "trace") onVariant(ev.data);
          else if (ev.event === "error") {
            failed = true;
            onError(ev.data.message);
          } else setBusy((b) => b && { ...b, chars: b.chars + ev.data.text.length }); // counted, not shown (N3)
        }, controller.signal);
      }
    } catch (err) {
      if (!controller.signal.aborted) onError((err as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <details className="what-if" onToggle={(e) => e.currentTarget.open && void loadModels()}>
      <summary>{t("whatIf")}{variants.length > 0 && ` (${variants.length})`}</summary>
      <p className="note">{t("whatIfNote")}</p>
      <form onSubmit={submit}>
        <label>
          {t("whatIfText")}
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={20000}
            placeholder={t("whatIfHint")} />
        </label>
        <label>
          {t("model")}
          <input value={model} onChange={(e) => setModel(e.target.value)} list="branch-models" required />
        </label>
        <datalist id="branch-models">{models.map((m) => <option key={m} value={m} />)}</datalist>
        <label>
          {t("runs")}
          <select value={runs} onChange={(e) => setRuns(Number(e.target.value))}>
            {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
        <button type="submit" disabled={busy !== null || !model.trim()}>{t("whatIfStart")}</button>
        {busy && <button type="button" onClick={() => abort.current?.abort()}>{t("stopButton")}</button>}
        {busy && (
          <span role="status">
            {t("whatIfBusy")} {busy.step}: {busy.run}/{busy.of} · {busy.chars} {t("chars")}
          </span>
        )}
      </form>
      {variants.length > 0 && (
        <section aria-label={t("whatIfResults")}>
          <h3>{t("whatIfResults")}</h3>
          <ul>
            <li>{t("whatIfOriginal")}: <strong>{original?.outcome ?? t("runsUnclear")}</strong></li>
            {variants.map((v, i) => {
              const group = groupOf(v.id);
              const same = group !== undefined && group === original;
              return (
                <li key={v.id}>
                  <button type="button" className="link" onClick={() => onOpen(v)}>variant {i + 1}</button>
                  {" "}({t(branchOf(v)?.mode === "replace" ? "whatIfOwn" : "whatIfAgain")}):{" "}
                  <strong>{group?.outcome ?? t("runsUnclear")}</strong>
                  {group && original && (
                    <span className={same ? "note" : "different"}>
                      {" "}· {t(same ? "whatIfSame" : "whatIfDifferent")}
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </details>
  );
}
