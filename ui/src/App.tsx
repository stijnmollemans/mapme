import { useCallback, useRef, useState } from "react";
import { type ExportFormat, exportUrl } from "./api";
import { remember } from "./compare";
import { CompareView } from "./components/CompareView";
import { DetailPanel } from "./components/DetailPanel";
import { GraphView } from "./components/GraphView";
import { ListView } from "./components/ListView";
import { AttributionRun } from "./components/AttributionRun";
import { GraphImport, InternalsView } from "./components/InternalsView";
import { ImportForm, RunForm } from "./components/Sources";
import { type Lang, translator } from "./i18n";
import type { InternalGraphView, TraceView } from "./types";

const EXPORTS: [ExportFormat, string][] = [
  ["json", "JSON"], ["csv", "CSV"], ["graphml", "GraphML"], ["markdown", "Markdown"], ["pdf", "PDF"],
];

export default function App({ initialLang = "nl" as Lang }) {
  const [lang, setLang] = useState<Lang>(initialLang);
  const [trace, setTrace] = useState<TraceView | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [view, setView] = useState<"graph" | "list" | "compare" | "internals">("graph");
  const [internal, setInternal] = useState<InternalGraphView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [exportRaw, setExportRaw] = useState(false);
  const [history, setHistory] = useState<TraceView[]>([]);
  const t = translator(lang);

  const currentId = useRef<string | null>(null);
  const onTrace = useCallback((tv: TraceView) => {
    // Keep the selection when the same trace is updated (annotations, type changes).
    if (currentId.current !== tv.id) {
      currentId.current = tv.id;
      setSelected(tv.nodes[0]?.id ?? null);
      setExportRaw(false);
    }
    setTrace(tv);
    setHistory((h) => remember(h, tv));
    setError(null);
  }, []);
  const onSelect = useCallback((id: string) => setSelected(id), []);
  const onGraph = useCallback((g: InternalGraphView) => {
    setInternal(g);
    setView("internals");
    setError(null);
  }, []);
  const graphImport = (
    <GraphImport lang={lang} trace={trace} onGraph={onGraph} onTrace={onTrace} onError={setError} />
  );

  return (
    <div className="app" lang={lang}>
      <header>
        <div>
          <h1>{t("title")}</h1>
          <p>{t("tagline")}</p>
        </div>
        <label className="inline">
          {t("language")}
          <select value={lang} onChange={(e) => setLang(e.target.value as Lang)}>
            <option value="nl">Nederlands</option>
            <option value="en">English</option>
          </select>
        </label>
      </header>

      <section className="sources">
        <RunForm lang={lang} onTrace={onTrace} onError={setError} />
        <ImportForm lang={lang} onTrace={onTrace} onError={setError} />
        {!trace && !internal && (
          <div className="panel">
            <h2>{t("internalsTitle")}</h2>
            {graphImport}
          </div>
        )}
      </section>

      {error && <p className="error" role="alert">{t("error")}: {error}</p>}

      {(trace || internal) && (
        <main>
          {trace && view !== "internals" && (
            <div className="disclaimer" role="note">{trace.meta.disclaimer}</div>
          )}
          <div className="toolbar">
            {trace ? <span>
              {trace.meta.model} · {trace.nodes.length} {t("steps")}
              {trace.meta.remote && <span className="badge">{t("remoteBadge")}</span>}
            </span> : <span>{t("internalsTitle")}</span>}
            <div role="tablist">
              <button role="tab" aria-selected={view === "graph"} disabled={!trace}
                onClick={() => setView("graph")}>
                {t("graph")}
              </button>
              <button role="tab" aria-selected={view === "list"} disabled={!trace}
                onClick={() => setView("list")}>
                {t("list")}
              </button>
              <button role="tab" aria-selected={view === "compare"} disabled={history.length < 2}
                title={history.length < 2 ? t("compareNeedTwo") : undefined}
                onClick={() => setView("compare")}>
                {t("compare")}
              </button>
              <button role="tab" aria-selected={view === "internals"}
                onClick={() => setView("internals")}>
                {t("internals")}
              </button>
            </div>
            {trace && <span className="export">
              {t("export")}:{" "}
              {EXPORTS.map(([f, name]) => (
                <a key={f} href={exportUrl(trace.id, f, exportRaw)} download>{name}</a>
              ))}
              {trace.has_raw && (
                <label className="inline">
                  <input type="checkbox" checked={exportRaw}
                    onChange={(e) => setExportRaw(e.target.checked)} />
                  {t("exportRaw")}
                </label>
              )}
              {exportRaw && <span className="warning-inline" role="alert">{t("exportRawWarning")}</span>}
            </span>}
          </div>
          {view === "internals" || !trace ? (
            <section className="internals-tab">
              <div className="internals-sources">
                <div className="panel">{graphImport}</div>
                <AttributionRun lang={lang} trace={trace} onGraph={onGraph} onError={setError} />
              </div>
              {internal && <InternalsView key={internal.id} view={internal} lang={lang}
                onGraph={setInternal} onError={setError} />}
            </section>
          ) : view === "compare" && history.length >= 2 ? (
            <CompareView key={trace.id} history={history} currentId={trace.id} lang={lang} />
          ) : (
            <>
            <div className="workspace">
              {view === "graph" ? (
                <GraphView trace={trace} lang={lang} selected={selected} onSelect={onSelect}
                  label={t("graph")} />
              ) : (
                <ListView trace={trace} lang={lang} selected={selected} onSelect={onSelect}
                  label={t("list")} />
              )}
              <DetailPanel trace={trace} lang={lang} nodeId={selected} onSelect={onSelect}
                onTrace={onTrace} onError={setError} />
            </div>
            <section className="answer">
              <h2>{t("answer")}</h2>
              <p>{trace.answer}</p>
            </section>
            </>
          )}
        </main>
      )}
    </div>
  );
}
