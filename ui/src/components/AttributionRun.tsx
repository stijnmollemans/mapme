import { type FormEvent, useEffect, useRef, useState } from "react";
import { internalsModels, runAttribution } from "../api";
import { type Lang, translator } from "../i18n";
import type { InternalGraphView, InternalsModels, TraceView } from "../types";

const STAGES = ["check", "load", "attribute", "prune", "build"] as const;

interface Props {
  lang: Lang;
  trace: TraceView | null;
  onGraph: (g: InternalGraphView) => void;
  onError: (msg: string) => void;
}

/** Compute an attribution graph locally (spec-fase2 G2, G3, M2, M4, M6). */
export function AttributionRun({ lang, trace, onGraph, onError }: Props) {
  const t = translator(lang);
  const [info, setInfo] = useState<InternalsModels | null>(null);
  const [modelId, setModelId] = useState("");
  const [prompt, setPrompt] = useState(trace?.prompt ?? "");
  const [target, setTarget] = useState("");
  const [consent, setConsent] = useState(false);
  const [stage, setStage] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    internalsModels().then((m) => {
      setInfo(m);
      setModelId(m.models.find((x) => x.default)?.id ?? m.models[0]?.id ?? "");
    }, (err: Error) => onError(err.message));
  }, [onError]);
  useEffect(() => setConsent(false), [modelId]); // consent is per model (M4)
  useEffect(() => () => abort.current?.abort(), []);

  if (!info) return null;
  const model = info.models.find((m) => m.id === modelId);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const ctrl = new AbortController();
    abort.current = ctrl;
    setStage("check");
    try {
      await runAttribution(
        { model_id: modelId, prompt, target: target || undefined, confirm_download: consent },
        (ev) => {
          if (ev.event === "stage") setStage(ev.data.stage);
          else if (ev.event === "graph") onGraph(ev.data);
          else onError(ev.data.message);
        },
        ctrl.signal,
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") onError((err as Error).message);
    } finally {
      setStage(null);
      abort.current = null;
    }
  }

  return (
    <form className="panel attribution-run" onSubmit={submit} aria-label={t("computeTitle")}>
      <h2>{t("computeTitle")}</h2>
      {!info.extra_installed && (
        <p className="warning-inline">{t("extraMissing")} <code>{info.install_hint}</code></p>
      )}
      <label>
        {t("model")}
        <select value={modelId} onChange={(e) => setModelId(e.target.value)} disabled={!!stage}>
          {info.models.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label}{m.default ? ` (${t("recommended")})` : ""}{m.notes.length ? ` · ${m.notes.join(", ")}` : ""}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t("computePrompt")}
        <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={2} required
          disabled={!!stage} />
      </label>
      <label>
        {t("computeTarget")}
        <input value={target} onChange={(e) => setTarget(e.target.value)} disabled={!!stage}
          placeholder={t("computeTargetHint")} />
      </label>
      {model && (
        <div className="download-info">
          <p>
            {t("downloadInfo")} <a href={model.model_url} target="_blank" rel="noreferrer">{model.hf_model}</a>{" "}
            (~{model.weights_gb} GB, {t("license")} {model.license}) {t("and")}{" "}
            <a href={model.transcoders.url} target="_blank" rel="noreferrer">{model.transcoders.ref}</a>{" "}
            ({model.transcoders.license ? `${t("license")} ${model.transcoders.license}` : t("checkModelCard")}).{" "}
            {t("memoryNeeded")} ~{model.min_memory_gb} GB.
          </p>
          <label className="inline">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)}
              disabled={!!stage} />
            {t("downloadConsent")}
          </label>
        </div>
      )}
      {stage ? (
        <div className="run-progress" role="status">
          <ol>
            {STAGES.map((s) => (
              <li key={s} aria-current={s === stage ? "step" : undefined}
                className={STAGES.indexOf(s) < STAGES.indexOf(stage as never) ? "done" : undefined}>
                {t(`stage_${s}` as never)}
              </li>
            ))}
          </ol>
          <button type="button" onClick={() => abort.current?.abort()}>{t("cancel")}</button>
        </div>
      ) : (
        <button type="submit" disabled={!info.extra_installed || !consent || !prompt.trim()}>
          {t("computeButton")}
        </button>
      )}
    </form>
  );
}
