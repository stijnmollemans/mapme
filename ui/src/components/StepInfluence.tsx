import { useEffect, useRef, useState } from "react";
import { internalsModels, runStepInfluence } from "../api";
import { EDGE_LABELS, type Lang, translator } from "../i18n";
import { compareInfluence, PROMPT_STEP } from "../internals";
import type { InternalsModels, TraceView } from "../types";

interface Props {
  trace: TraceView;
  nodeId: string;
  lang: Lang;
  onSelect: (id: string) => void;
  onTrace: (t: TraceView) => void;
  onError: (msg: string) => void;
}

/** "Interne invloed" for one reasoning step (spec-fase2 G5, G6, M7: a table). */
export function StepInfluence({ trace, nodeId, lang, onSelect, onTrace, onError }: Props) {
  const t = translator(lang);
  const shares = trace.internals?.step_influence[nodeId];
  const effects = trace.internals?.step_effects?.[nodeId];
  const percent = (p: number) => `${Math.round(p * 100)}%`;
  const [open, setOpen] = useState(false);
  const [info, setInfo] = useState<InternalsModels | null>(null);
  const [modelId, setModelId] = useState("");
  const [consent, setConsent] = useState(false);
  const [stage, setStage] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!open || info) return;
    internalsModels().then((m) => {
      setInfo(m);
      setModelId(m.models.find((x) => x.default)?.id ?? "");
    }, (err: Error) => onError(err.message));
  }, [open, info, onError]);
  useEffect(() => setConsent(false), [modelId]);
  useEffect(() => () => abort.current?.abort(), []);

  const index = (id: string) => trace.nodes.findIndex((n) => n.id === id) + 1;
  const name = (id: string) => (id === PROMPT_STEP ? t("prompt") : `#${index(id)}`);

  async function run() {
    const ctrl = new AbortController();
    abort.current = ctrl;
    setStage("check");
    try {
      await runStepInfluence(
        { trace_id: trace.id, node_id: nodeId, model_id: modelId, confirm_download: consent },
        (ev) => {
          if (ev.event === "stage") setStage(ev.data.stage);
          else if (ev.event === "influence") onTrace(ev.data.trace);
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

  const model = info?.models.find((m) => m.id === modelId);
  return (
    <section className="step-influence" aria-label={t("stepInfluence")}>
      <h3>{t("stepInfluence")}</h3>
      {shares ? (
        <>
          <table>
            <thead>
              <tr><th>{t("step")}</th><th>{t("internalShare")}</th><th>{t("textRelation")}</th>
                {effects && <th>{t("stepEffect")}</th>}</tr>
            </thead>
            <tbody>
              {compareInfluence(trace, nodeId, shares).map((r) => (
                <tr key={r.step} className={r.flag ?? undefined}>
                  <td>
                    {r.step === PROMPT_STEP ? name(r.step) : (
                      <button type="button" className="link" onClick={() => onSelect(r.step)}>
                        {name(r.step)}
                      </button>
                    )}
                  </td>
                  <td>
                    <span className="bar" style={{ width: `${Math.round(r.share * 60)}px` }} />{" "}
                    {Math.round(r.share * 100)}%
                  </td>
                  <td>
                    {r.relation ? EDGE_LABELS[lang][r.relation] : "–"}
                    {r.flag && <>{" "}<span className="tag">{t(r.flag)}</span></>}
                  </td>
                  {effects && (
                    <td>
                      {r.effect && r.without !== null && (
                        <>
                          <span className={`tag effect-${r.effect}`}>{t(`effect_${r.effect}`)}</span>{" "}
                          {percent(effects.probability)} → {percent(r.without)}
                        </>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="note">{t("stepInfluenceNote")}</p>
          <p className="note">{t(effects ? "stepEffectNote" : "oldWeighting")}</p>
        </>
      ) : !open ? (
        <button type="button" onClick={() => setOpen(true)}>{t("computeInfluence")}</button>
      ) : !info ? null : (
        <div className="influence-run">
          {!info.extra_installed && (
            <p className="warning-inline">{t("extraMissing")} <code>{info.install_hint}</code></p>
          )}
          <label>
            {t("model")}
            <select value={modelId} onChange={(e) => setModelId(e.target.value)} disabled={!!stage}>
              {info.models.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
            </select>
          </label>
          {model && (
            <label className="inline">
              <input type="checkbox" checked={consent} disabled={!!stage}
                onChange={(e) => setConsent(e.target.checked)} />
              {t("influenceConsent")} ({model.hf_model}, ~{model.weights_gb} GB)
            </label>
          )}
          <p className="note">{t("influenceSameText")}</p>
          {stage ? (
            <p role="status">
              {t(`stage_${stage}` as never)}…{" "}
              <button type="button" onClick={() => abort.current?.abort()}>{t("cancel")}</button>
            </p>
          ) : (
            <button type="button" onClick={run} disabled={!info.extra_installed || !consent}>
              {t("computeButton")}
            </button>
          )}
        </div>
      )}
    </section>
  );
}
