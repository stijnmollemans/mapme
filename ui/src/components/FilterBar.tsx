import { NODE_LABELS, type Lang, translator } from "../i18n";
import { NO_FILTER, type StepFilter } from "../signals";

/** Search and filter steps (spec-fase3 H7). Works on summaries and notes, not on raw text. */
export function FilterBar({ filter, onChange, matches, total, lang }: {
  filter: StepFilter;
  onChange: (f: StepFilter) => void;
  matches: number | null;
  total: number;
  lang: Lang;
}) {
  const t = translator(lang);
  return (
    <div className="filter-bar" role="search">
      <label className="inline">
        {t("search")}
        <input type="search" value={filter.text} placeholder={t("searchHint")}
          onChange={(e) => onChange({ ...filter, text: e.target.value })} />
      </label>
      <label className="inline">
        {t("filterType")}
        <select value={filter.type}
          onChange={(e) => onChange({ ...filter, type: e.target.value as StepFilter["type"] })}>
          <option value="">{t("all")}</option>
          {Object.entries(NODE_LABELS[lang]).map(([v, name]) => <option key={v} value={v}>{name}</option>)}
        </select>
      </label>
      <label className="inline">
        {t("filterOnly")}
        <select value={filter.only}
          onChange={(e) => onChange({ ...filter, only: e.target.value as StepFilter["only"] })}>
          <option value="">{t("all")}</option>
          <option value="signals">{t("withSignal")}</option>
          <option value="notes">{t("withNote")}</option>
        </select>
      </label>
      <span role="status">{matches !== null && `${matches} / ${total} ${t("steps")}`}</span>
      {matches !== null && (
        <button type="button" onClick={() => onChange(NO_FILTER)}>{t("clearFilter")}</button>
      )}
    </div>
  );
}
