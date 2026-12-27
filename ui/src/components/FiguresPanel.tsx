import { type Lang, translator } from "../i18n";
import { stepNumber } from "../signals";
import type { Figure, TraceView } from "../types";

/** Most doubtful first. A calculation in the answer counts as calculated, just like one in a step. */
const GROUPS = ["answer", "miscalculated", "tainted", "stated", "tool", "calculated", "question"] as const;
const groupOf = (f: Figure) => (f.origin === "answer_calculated" ? "calculated" : f.origin);

/** Where does each figure in the answer come from? (spec-fase4 J1, J3) */
export function FiguresPanel({ trace, lang, onSelect }: {
  trace: TraceView; lang: Lang; onSelect: (id: string) => void;
}) {
  const t = translator(lang);
  const { answer = [], unused = [] } = trace.figures ?? {};
  if (answer.length === 0 && unused.length === 0) return null;
  return (
    <section className="signals figures" aria-label={t("figures")}>
      <h2>{t("figures")}</h2>
      <dl>
        {GROUPS.map((group) => {
          const found = answer.filter((f) => groupOf(f) === group);
          return found.length > 0 && (
            <div key={group} className={`origin-${group}`}>
              <dt>{t(`figures_${group}`)}</dt>
              {found.map((f) => (
                <dd key={f.value}>
                  <strong>{f.value}</strong>
                  {f.node_id && (
                    <>{" "}<button type="button" className="link" onClick={() => onSelect(f.node_id!)}>
                      {t("step").toLowerCase()} {stepNumber(trace, f.node_id)}
                    </button></>
                  )}
                </dd>
              ))}
            </div>
          );
        })}
        {unused.length > 0 && (
          <div className="origin-unused">
            <dt>{t("figuresUnused")}</dt>
            {unused.map((value) => <dd key={value}><strong>{value}</strong></dd>)}
          </div>
        )}
      </dl>
      <p className="note">{t("figuresNote")}</p>
    </section>
  );
}
