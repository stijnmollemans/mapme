import { useState } from "react";
import { compareTraces, traceLabel } from "../compare";
import { flags, typeName, typeStyle } from "../graph";
import { NODE_LABELS, type Lang, translator } from "../i18n";
import type { TraceView } from "../types";

interface Props {
  history: TraceView[];
  currentId: string;
  lang: Lang;
}

/** F9: two traces side by side, with step counts per type. */
export function CompareView({ history, currentId, lang }: Props) {
  const t = translator(lang);
  const current = history.findIndex((h) => h.id === currentId);
  const fallback = current === 0 ? 1 : 0;
  const [leftId, setLeftId] = useState(history[fallback]?.id ?? "");
  const [rightId, setRightId] = useState(currentId);
  const left = history.find((h) => h.id === leftId) ?? history[fallback];
  const right = history.find((h) => h.id === rightId) ?? history[current];
  if (!left || !right) return <p>{t("compareNeedTwo")}</p>;
  const cmp = compareTraces(left, right);

  const picker = (value: string, onChange: (id: string) => void, label: string) => (
    <label>
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {history.map((h, i) => <option key={h.id} value={h.id}>{traceLabel(h, i)}</option>)}
      </select>
    </label>
  );

  const column = (tv: TraceView, side: string) => (
    <section className="compare-col" aria-label={side}>
      <p className="note">{tv.meta.model} · {tv.meta.adapter}
        {Object.keys(tv.meta.params).length > 0 &&
          ` · ${Object.entries(tv.meta.params).map(([k, v]) => `${k}: ${String(v)}`).join(", ")}`}</p>
      <ol className="steps compare-steps">
        {tv.nodes.map((n, i) => (
          <li key={n.id} style={typeStyle(n.type)}>
            <span className="step-number">{i + 1}</span>
            <strong>{typeName(n, lang)}{flags(n.annotations, lang)}</strong> {n.summary}
          </li>
        ))}
      </ol>
      <h3>{t("answer")}</h3>
      <p className="answer-text">{tv.answer}</p>
    </section>
  );

  return (
    <div className="compare">
      <div className="compare-pickers">
        {picker(left.id, setLeftId, t("compareLeft"))}
        {picker(right.id, setRightId, t("compareRight"))}
      </div>
      {!cmp.samePrompt && <p className="warning" role="note">{t("compareDifferentPrompt")}</p>}
      {left.id === right.id && <p className="note">{t("compareSame")}</p>}
      <table className="compare-table">
        <caption>{t("compareCounts")}</caption>
        <thead>
          <tr><th scope="col">{t("type")}</th><th scope="col">{t("compareLeft")}</th>
            <th scope="col">{t("compareRight")}</th></tr>
        </thead>
        <tbody>
          {cmp.rows.map((r) => (
            <tr key={r.type}>
              <th scope="row">{NODE_LABELS[lang][r.type]}</th>
              <td>{r.left}</td><td>{r.right}</td>
            </tr>
          ))}
          <tr className="total">
            <th scope="row">{t("steps")}</th><td>{cmp.left.steps}</td><td>{cmp.right.steps}</td>
          </tr>
        </tbody>
      </table>
      <div className="compare-cols">
        {column(left, t("compareLeft"))}
        {column(right, t("compareRight"))}
      </div>
    </div>
  );
}
