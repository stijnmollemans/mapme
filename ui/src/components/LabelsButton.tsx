import { useEffect, useState } from "react";
import { fetchLabels, internalsModels } from "../api";
import { type Lang, translator } from "../i18n";
import type { InternalGraphView, SupportedModel } from "../types";

interface Props {
  view: InternalGraphView;
  lang: Lang;
  onGraph: (g: InternalGraphView) => void;
  onError: (msg: string) => void;
}

/** Neuronpedia labels behind explicit consent (spec-fase2 G7, M4). */
export function LabelsButton({ view, lang, onGraph, onError }: Props) {
  const t = translator(lang);
  const [open, setOpen] = useState(false);
  const [models, setModels] = useState<SupportedModel[]>([]);
  const [modelId, setModelId] = useState("");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<number | null>(null);

  useEffect(() => {
    if (!open || models.length) return;
    internalsModels().then((m) => {
      const usable = m.models.filter((x) => x.labels_available);
      setModels(usable);
      const scan = view.graph.metadata.scan;
      setModelId((usable.find((x) => x.transcoders.ref === scan) ?? usable[0])?.id ?? "");
    }, (err: Error) => onError(err.message));
  }, [open, models.length, view, onError]);

  async function go() {
    setBusy(true);
    try {
      const res = await fetchLabels(view.id, modelId);
      setResult(res.labelled);
      onGraph(res);
    } catch (err) {
      onError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!open) {
    return <button type="button" onClick={() => setOpen(true)}>{t("labelsButton")}</button>;
  }
  return (
    <div className="labels-consent" role="group" aria-label={t("labelsButton")}>
      {models.length === 0 ? <span>{t("labelsNone")}</span> : (
        <>
          <select aria-label={t("model")} value={modelId} onChange={(e) => setModelId(e.target.value)}>
            {models.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
          </select>
          <label className="inline">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            {t("labelsConsent")}
          </label>
          <button type="button" disabled={!consent || busy} onClick={go}>{t("labelsFetch")}</button>
          {result !== null && <span role="status">{result} {t("labelsDone")}</span>}
        </>
      )}
    </div>
  );
}
