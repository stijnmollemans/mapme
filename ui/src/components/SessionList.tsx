import { useState } from "react";
import { deleteTrace, getTrace, listTraces, type TraceSummary } from "../api";
import { type Lang, translator } from "../i18n";
import type { TraceView } from "../types";

/** Reopen or erase traces that are still in the memory of the local server (spec-fase3 H6). */
export function SessionList({ lang, onTrace, onDeleted, onError }: {
  lang: Lang;
  onTrace: (t: TraceView) => void;
  onDeleted: (id: string) => void;
  onError: (msg: string) => void;
}) {
  const t = translator(lang);
  const [items, setItems] = useState<TraceSummary[] | null>(null);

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
    <section className="session">
      <button type="button" aria-expanded={items !== null} onClick={toggle}>{t("session")}</button>
      {items && (
        <div className="panel">
          <p className="note">{t("sessionNote")}</p>
          {items.length === 0 ? <p>{t("sessionEmpty")}</p> : (
            <ul>
              {items.map((x) => (
                <li key={x.id}>
                  <button type="button" className="link" onClick={() => open(x.id)}>
                    {x.prompt || t("noPrompt")}
                  </button>{" "}
                  <span className="note">
                    {x.model} · {x.steps} {t("steps")} · {new Date(x.created).toLocaleString(lang)}
                  </span>{" "}
                  <button type="button" onClick={() => erase(x.id)}
                    aria-label={`${t("erase")}: ${x.prompt || x.id}`}>{t("erase")}</button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
