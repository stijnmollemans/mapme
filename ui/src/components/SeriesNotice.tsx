import { type Lang, translator } from "../i18n";
import type { TraceView } from "../types";
import { Icon } from "./Icon";

interface Props {
  lang: Lang;
  series: TraceView["series"] | null;
  onClose: () => void;
}

/** After an import with several runs: how many were opened, where they are and what was unreadable. */
export function SeriesNotice({ lang, series, onClose }: Props) {
  const t = translator(lang);
  // The status region is always there: a screen reader only announces a change in one it knows.
  return (
    <div className={series ? "saved" : undefined}>
      <p role="status">
        {series && `${t("seriesOpened")} ${series.opened}. ${t("seriesWhere")}`}
        {series && series.failed > 0 && ` ${t("seriesFailed")} ${series.failed}.`}
      </p>
      {series && (
        <button type="button" className="icon-button" aria-label={t("dismiss")} title={t("dismiss")}
          onClick={onClose}><Icon name="close" /></button>
      )}
    </div>
  );
}
