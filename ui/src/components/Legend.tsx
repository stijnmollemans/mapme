import { NODE_TYPES, traceStats } from "../compare";
import { NODE_BORDERS, NODE_COLORS } from "../graph";
import { NODE_LABELS, type Lang, translator } from "../i18n";
import type { StepFilter } from "../signals";
import type { TraceView } from "../types";

/** Explains the colours and filters on a step type with one click. */
export function Legend({ trace, lang, type, onType }: {
  trace: TraceView; lang: Lang; type: StepFilter["type"]; onType: (type: StepFilter["type"]) => void;
}) {
  const t = translator(lang);
  const { byType } = traceStats(trace);
  // A chosen type stays visible when its last step gets another type; otherwise it can't be undone here.
  const shown = NODE_TYPES.filter((k) => byType[k] > 0 || k === type);
  return (
    <div className="legend" role="group" aria-label={t("legend")}>
      {shown.map((k) => (
        <button key={k} type="button" className="chip" aria-pressed={type === k}
          onClick={() => onType(type === k ? "" : k)}>
          <span className="swatch" style={{ background: NODE_COLORS[k], borderColor: NODE_BORDERS[k] }} />
          {NODE_LABELS[lang][k]} <span className="count">{byType[k]}</span>
        </button>
      ))}
    </div>
  );
}
