import { useCallback, useRef, useState } from "react";
import { datasetUrl, deleteTrace, getTrace, listTraces, type TraceSummary } from "../api";
import { type Lang, LOCALES, modelName, translator } from "../i18n";
import type { TraceView } from "../types";
import { useDismiss } from "../useDismiss";
import { Icon } from "./Icon";

/** Reopen or erase traces that are still in the memory of the local server (spec-fase3 H6). */
export function SessionList({ lang, onTrace, onDeleted, onError }: {
  lang: Lang;
  onTrace: (t: TraceView) => void;
  onDeleted: (id: string) => void;
  onError: (msg: string) => void;
}) {
  const t = translator(lang);
  const [items, setItems] = useState<TraceSummary[] | null>(null);

  const [raw, setRaw] = useState(false);
  const root = useRef<HTMLElement>(null);
  useDismiss(root, items !== null, useCallback(() => setItems(null), []));

  async function attempt(action: () => Promise<void>) {
    try {
      await action();
    } catch (err) {
      onError((err as Error).message);
    }
  }
  const toggle = () => attempt(async () => setItems(items ? null : await listTraces()));
  const open = (id: string) => attempt(async () => {
    onTrace(await getTrace(id));
    setItems(null);
  });
  const erase = (id: string) => attempt(async () => {
    await deleteTrace(id);
    onDeleted(id);
    setItems((list) => list?.filter((x) => x.id !== id) ?? null);
  });

  return (
    <section className="session menu" ref={root}>
      <button type="button" aria-expanded={items !== null} onClick={toggle}>
        <Icon name="history" />{t("session")}
      </button>
      {items && (
        <div className="menu-panel">
          <p className="note">{t("sessionNote")}</p>
          {items.length === 0 ? <p>{t("sessionEmpty")}</p> : (
            <ul>
              {items.map((x) => (
                <li key={x.id}>
                  <button type="button" className="link session-open" onClick={() => open(x.id)}>
                    {x.prompt || t("noPrompt")}
                  </button>{" "}
                  <span className="note">
                    {modelName(x.model, lang)} · {x.steps} {t("steps")} · {new Date(x.created).toLocaleString(LOCALES[lang])}
                  </span>{" "}
                  <button type="button" className="quiet" onClick={() => erase(x.id)}
                    aria-label={`${t("erase")}: ${x.prompt || x.id}`}>{t("erase")}</button>
                </li>
              ))}
            </ul>
          )}
          {items.length > 0 && (
            <div className="dataset">
              <a href={datasetUrl(raw)} download>{t(raw ? "datasetRaw" : "dataset")}</a>
              <p className="note">{t("datasetNote")}</p>
              <label className="inline">
                <input type="checkbox" checked={raw} onChange={(e) => setRaw(e.target.checked)} />
                {t("datasetRawOption")}
              </label>
              {raw && <p className="warning" role="alert">{t("datasetRawWarning")}</p>}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
