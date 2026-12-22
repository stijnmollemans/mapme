import { useCallback, useRef, useState } from "react";
import { type ExportFormat, exportUrl } from "../api";
import { type Lang, translator } from "../i18n";
import type { TraceView } from "../types";
import { useDismiss } from "../useDismiss";
import { Icon } from "./Icon";

const EXPORTS: [ExportFormat, string][] = [
  ["analysis", ""], ["json", "JSON"], ["csv", "CSV"], ["graphml", "GraphML"],
  ["markdown", "Markdown"], ["pdf", "PDF"],
];

/** All exports of a trace in one menu; raw text stays an explicit, warned choice (N3). */
export function ExportMenu({ trace, lang }: { trace: TraceView; lang: Lang }) {
  const t = translator(lang);
  const [open, setOpen] = useState(false);
  const [raw, setRaw] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  useDismiss(root, open, useCallback(() => setOpen(false), []));

  return (
    <div className="menu" ref={root}>
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        <Icon name="download" />{t("export")}
      </button>
      {open && (
        <div className="menu-panel export-menu">
          <ul>
            {EXPORTS.map(([format, name]) => (
              <li key={format}>
                <a href={exportUrl(trace.id, format, raw)} download aria-describedby={`export-${format}`}>
                  {name || t("export_analysis_name")}
                </a>
                <span className="note" id={`export-${format}`}>{t(`export_${format}`)}</span>
              </li>
            ))}
          </ul>
          {trace.has_raw && (
            <label className="inline">
              <input type="checkbox" checked={raw} onChange={(e) => setRaw(e.target.checked)} />
              {t("exportRaw")}
            </label>
          )}
          {raw && <p className="warning" role="alert">{t("exportRawWarning")}</p>}
        </div>
      )}
    </div>
  );
}
