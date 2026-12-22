import { useEffect, useState } from "react";
import { type AnswerComparison, compareAnswers } from "../api";
import { sameQuestion } from "../compare";
import { type Lang, translator } from "../i18n";
import type { TraceView } from "../types";

/** Do several runs of the same question agree? (spec-fase3 H11) */
export function RunsPanel({ trace, history, lang, onTrace }: {
  trace: TraceView; history: TraceView[]; lang: Lang; onTrace: (t: TraceView) => void;
}) {
  const t = translator(lang);
  const runs = sameQuestion(history, trace);
  const ids = runs.map((r) => r.id).join(",");
  const [result, setResult] = useState<{ ids: string; data: AnswerComparison } | null>(null);

  useEffect(() => {
    if (!ids.includes(",")) return;
    let current = true;
    compareAnswers(ids.split(","))
      .then((data) => { if (current) setResult({ ids, data }); })
      .catch(() => { if (current) setResult(null); }); // e.g. a run was erased meanwhile
    return () => { current = false; };
  }, [ids]);

  if (runs.length < 2 || result?.ids !== ids) return null;
  const { groups, unclear } = result.data;
  const links = (found: string[]) => found.map((id) => {
    const i = runs.findIndex((r) => r.id === id);
    return (
      <button key={id} type="button" className="link" aria-current={id === trace.id}
        onClick={() => onTrace(runs[i]!)}>run {i + 1}</button>
    );
  });
  return (
    <section className={`signals runs${groups.length > 1 ? " found" : ""}`} aria-label={t("runsTitle")}>
      <h2>{t("runsTitle")} ({runs.length})</h2>
      {groups.length > 0 && <p>{t(groups.length > 1 ? "runsDisagree" : "runsAgree")}</p>}
      <ul>
        {groups.map((g) => (
          <li key={g.trace_ids[0]}>{g.trace_ids.length}× <strong>{g.outcome}</strong> {links(g.trace_ids)}</li>
        ))}
        {unclear.length > 0 && <li>{unclear.length}× {t("runsUnclear")} {links(unclear)}</li>}
      </ul>
      <p className="note">{t("runsNote")}</p>
    </section>
  );
}
