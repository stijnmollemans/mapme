import { type Lang, translator } from "../i18n";
import { describeSignal, stepNumber } from "../signals";
import type { TraceView } from "../types";

const SHOWN = 8;

function showAnswer() {
  const answer = document.getElementById("answer");
  answer?.scrollIntoView?.({ behavior: "smooth", block: "center" });
  answer?.focus({ preventScroll: true });
}

/** Steps worth a second look (spec-fase3 H4). A hint, never a verdict. */
export function SignalsPanel({ trace, lang, onSelect }: {
  trace: TraceView; lang: Lang; onSelect: (id: string) => void;
}) {
  const t = translator(lang);
  const signals = trace.signals ?? [];
  const item = (s: (typeof signals)[number], i: number) => (
    <li key={i}>
      {s.node_id === null ? (
        <button type="button" className="link" onClick={showAnswer}>{t("answer")}</button>
      ) : (
        <button type="button" className="link" onClick={() => onSelect(s.node_id!)}>
          {t("step")} {stepNumber(trace, s.node_id)}
        </button>
      )}{" "}
      {describeSignal(s, trace, lang)}
    </li>
  );
  return (
    <section className={`signals${signals.length ? " found" : ""}`} aria-label={t("signals")}>
      <h2>{t("signals")} ({signals.length})</h2>
      {signals.length === 0 ? <p>{t("signalsNone")}</p> : <ul>{signals.slice(0, SHOWN).map(item)}</ul>}
      {signals.length > SHOWN && (
        <details>
          <summary>+{signals.length - SHOWN} {t("signalsMore")}</summary>
          <ul>{signals.slice(SHOWN).map(item)}</ul>
        </details>
      )}
      <p className="note">
        {t("signalsNote")}{trace.signals_complete === false && ` ${t("signalsIncomplete")}`}
      </p>
    </section>
  );
}
