import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { branchOf, remember } from "./compare";
import { CompareView } from "./components/CompareView";
import { DetailPanel } from "./components/DetailPanel";
import { GraphView } from "./components/GraphView";
import { ListView } from "./components/ListView";
import { AttributionRun } from "./components/AttributionRun";
import { GraphImport, InternalsView } from "./components/InternalsView";
import { ExportMenu } from "./components/ExportMenu";
import { FilterBar } from "./components/FilterBar";
import { FiguresPanel } from "./components/FiguresPanel";
import { Icon, Logo } from "./components/Icon";
import { Legend } from "./components/Legend";
import { SavedNotice } from "./components/SavedNotice";
import { SessionList } from "./components/SessionList";
import { ModelCheck } from "./components/ModelCheck";
import { ModelSummaries } from "./components/ModelSummaries";
import { ReviewPanel } from "./components/ReviewPanel";
import { RunsPanel } from "./components/RunsPanel";
import { SignalsPanel } from "./components/SignalsPanel";
import { SeriesNotice } from "./components/SeriesNotice";
import { ImportForm, RunForm, SampleButton } from "./components/Sources";
import { inLanguage, type Lang, LANGUAGES, modelName, translator } from "./i18n";
import { matchingSteps, NO_FILTER, type StepFilter } from "./signals";
import type { GraphLayout } from "./graph";
import type { InternalGraphView, TraceView } from "./types";

type View = "graph" | "list" | "compare" | "internals";

export default function App({ initialLang = "nl" as Lang }) {
  const [lang, setLang] = useState<Lang>(initialLang);
  const [trace, setTrace] = useState<TraceView | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [view, setView] = useState<View>("graph");
  const [internal, setInternal] = useState<InternalGraphView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [series, setSeries] = useState<TraceView["series"] | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(true);
  const [history, setHistory] = useState<TraceView[]>([]);
  const [layout, setLayout] = useState<GraphLayout>("spider");
  const [filter, setFilter] = useState<StepFilter>(NO_FILTER);
  const matches = useMemo(() => (trace ? matchingSteps(trace, filter) : null), [trace, filter]);
  const t = translator(lang);
  const started = trace !== null || internal !== null;
  const showSources = sourcesOpen || !started;

  // Opening or closing the input moves the focus along, so the keyboard never ends up on hidden fields.
  const heading = useRef<HTMLHeadingElement>(null);
  const sources = useRef<HTMLElement>(null);
  const focusNext = useRef<"heading" | "sources" | null>(null);
  useEffect(() => {
    if (focusNext.current === "heading") heading.current?.focus();
    if (focusNext.current === "sources") sources.current?.querySelector("textarea")?.focus();
    focusNext.current = null;
  }, [showSources]);
  const closeSources = useCallback(() => {
    focusNext.current = "heading";
    setSourcesOpen(false);
  }, []);
  function toggleSources() {
    focusNext.current = showSources ? "heading" : "sources";
    setSourcesOpen(!showSources);
  }

  const currentId = useRef<string | null>(null);
  const onTrace = useCallback((tv: TraceView) => {
    // Keep the selection when the same trace is updated (annotations, type changes).
    if (currentId.current !== tv.id) {
      currentId.current = tv.id;
      // A variant opens at the step where it leaves the original.
      setSelected((tv.nodes[(branchOf(tv)?.step ?? 1) - 1] ?? tv.nodes[0])?.id ?? null);
      setFilter(NO_FILTER);
      setSeries(tv.series ?? null);
    }
    setTrace(tv);
    setHistory((h) => remember(h, tv));
    setError(null);
  }, []);
  const onVariant = useCallback((tv: TraceView) => {
    setHistory((h) => remember(h, tv, 10, currentId.current ?? undefined));
  }, []);
  const onSelect = useCallback((id: string) => setSelected(id), []);
  const onDeleted = useCallback((id: string) => {
    setHistory((h) => h.filter((x) => x.id !== id));
    if (currentId.current === id) {
      currentId.current = null;
      setTrace(null);
      setSelected(null);
      setInternal(null); // it may belong to the erased trace
      setView("graph");
    }
  }, []);
  const onGraph = useCallback((g: InternalGraphView) => {
    setInternal(g);
    setView("internals");
    setError(null);
    closeSources();
  }, [closeSources]);
  const onReopen = useCallback((tv: TraceView) => {
    onTrace(tv);
    setView((v) => (v === "internals" ? "graph" : v));
    closeSources();
  }, [onTrace, closeSources]);
  const graphImport = (
    <GraphImport lang={lang} trace={trace} onGraph={onGraph} onTrace={onTrace} onError={setError} />
  );

  const tabs: { id: View; icon: "graph" | "list" | "compare" | "internals"; label: string; disabled: boolean }[] = [
    { id: "graph", icon: "graph", label: t("graph"), disabled: !trace },
    { id: "list", icon: "list", label: t("list"), disabled: !trace },
    { id: "compare", icon: "compare", label: t("compare"), disabled: history.length < 2 },
    { id: "internals", icon: "internals", label: t("internals"), disabled: false },
  ];
  const branch = trace && branchOf(trace);
  const origin = branch && history.find((h) => h.id === branch.from);
  const showInternals = view === "internals" || !trace;

  return (
    <div className="app" lang={lang}>
      <header className="topbar">
        <h1><Logo />{t("title")}</h1>
        <div className="topbar-actions">
          {started && (
            <button type="button" aria-expanded={showSources} aria-controls="sources" onClick={toggleSources}>
              <Icon name="plus" />{t("newAnalysis")}
            </button>
          )}
          <SessionList lang={lang} onTrace={onReopen} onDeleted={onDeleted} onError={setError} />
          <select aria-label={t("language")} value={lang} onChange={(e) => setLang(e.target.value as Lang)}>
            {Object.entries(LANGUAGES).map(([code, name]) => (
              <option key={code} value={code} lang={code}>{name}</option>
            ))}
          </select>
        </div>
      </header>

      {error && (
        <div className="error">
          <p role="alert">{t("error")}: {error}</p>
          <button type="button" className="icon-button" aria-label={t("dismiss")} title={t("dismiss")}
            onClick={() => setError(null)}><Icon name="close" /></button>
        </div>
      )}

      <SavedNotice lang={lang} />
      <SeriesNotice lang={lang} series={series} onClose={() => setSeries(null)} />

      {/* Hidden instead of removed, so that a run in progress goes on and keeps its stop button. */}
      <section className="start" id="sources" ref={sources} hidden={!showSources}>
        {!started && (
          <div className="intro">
            <h2>{t("startTitle")}</h2>
            <p>{t("startText")}</p>
            <SampleButton lang={lang} onTrace={onTrace} onError={setError} onDone={closeSources} />
          </div>
        )}
        <div className="sources">
          <RunForm lang={lang} onTrace={onTrace} onError={setError} onDone={closeSources} />
          <ImportForm lang={lang} onTrace={onTrace} onError={setError} onDone={closeSources} />
        </div>
        {!started && (
          <div className="panel start-internals">
            <div>
              <h2>{t("internalsTitle")}</h2>
              <p className="note">{t("internalsHint")}</p>
            </div>
            {graphImport}
          </div>
        )}
      </section>

      {started && (
        <main>
          <div className="analysis-head">
            <div className="analysis-title">
              <h2 ref={heading} tabIndex={-1}>
                {trace ? trace.prompt || t("noPrompt") : t("internalsTitle")}
              </h2>
              {trace && <p className="meta">
                <span>{modelName(trace.meta.model, lang)} · {trace.nodes.length} {t("steps")}</span>
                {trace.meta.remote && <span className="badge">{t("remoteBadge")}</span>}
                {trace.review && <span className={`badge verdict-${trace.review.verdict}`}>
                  {t(trace.review.verdict)}{trace.review.outdated && ` · ${t("reviewOutdatedShort")}`}</span>}
                {branch && <span className="badge">{t("variantFrom")} {branch.step}</span>}
                {origin && <button type="button" className="link" onClick={() => onTrace(origin)}>
                  {t("variantOrigin")}</button>}
              </p>}
            </div>
            <div className="analysis-actions">
              <div role="tablist">
                {tabs.map((tab) => (
                  <button key={tab.id} type="button" role="tab" aria-selected={view === tab.id}
                    disabled={tab.disabled} onClick={() => setView(tab.id)}
                    title={tab.id === "compare" && tab.disabled ? t("compareNeedTwo") : undefined}>
                    <Icon name={tab.icon} />{tab.label}
                  </button>
                ))}
              </div>
              {trace && <ExportMenu key={trace.id} trace={trace} lang={lang} />}
            </div>
          </div>
          {showInternals ? (
            <section className="internals-tab">
              {internal && <InternalsView key={internal.id} view={internal} lang={lang}
                onGraph={setInternal} onError={setError} />}
              <div className="internals-sources">
                <div className="panel">{graphImport}</div>
                <AttributionRun lang={lang} trace={trace} onGraph={onGraph} onError={setError} />
              </div>
            </section>
          ) : view === "compare" && history.length >= 2 ? (
            <CompareView key={trace.id} history={history} currentId={trace.id} lang={lang} />
          ) : (
            <div className="workspace with-insights">
              <div className="insights">
                <section className="answer" id="answer" tabIndex={-1} aria-label={t("answer")}>
                  <h2>{t("answer")}</h2>
                  {/* A long answer scrolls, so the keyboard must be able to reach it. */}
                  <p tabIndex={trace.answer.length > 300 ? 0 : undefined}>{trace.answer || t("none")}</p>
                </section>
                <RunsPanel trace={trace} history={history} lang={lang} onTrace={onTrace} />
                <SignalsPanel trace={trace} lang={lang} onSelect={onSelect} />
                <FiguresPanel trace={trace} lang={lang} onSelect={onSelect} />
                <ReviewPanel key={`review-${trace.id}`} trace={trace} lang={lang}
                  onTrace={onTrace} onError={setError} />
                {trace.has_raw && !trace.nodes.some((n) => n.turn) && (
                  <ModelCheck key={`check-${trace.id}`} trace={trace} lang={lang}
                    onTrace={onTrace} onError={setError} />
                )}
                {trace.has_raw && <ModelSummaries key={trace.id} trace={trace} lang={lang}
                  onTrace={onTrace} onError={setError} />}
              </div>
              <div className="stage">
                <FilterBar filter={filter} onChange={setFilter} matches={matches?.size ?? null}
                  total={trace.nodes.length} lang={lang} />
                <Legend trace={trace} lang={lang} type={filter.type}
                  onType={(type) => setFilter({ ...filter, type })} />
                {view === "graph" ? (
                  <GraphView trace={trace} lang={lang} selected={selected} onSelect={onSelect}
                    label={t("graph")} matches={matches} layout={layout} onLayout={setLayout} />
                ) : (
                  <ListView trace={trace} lang={lang} selected={selected} onSelect={onSelect}
                    label={t("list")} matches={matches} />
                )}
              </div>
              <DetailPanel trace={trace} lang={lang} nodeId={selected} onSelect={onSelect}
                history={history} onVariant={onVariant} onTrace={onTrace} onError={setError} />
            </div>
          )}
          {!showInternals && (
            <p className="disclaimer" role="note">{inLanguage(trace.meta.disclaimer, lang)}</p>
          )}
        </main>
      )}
    </div>
  );
}
