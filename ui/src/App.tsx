import { useCallback, useState } from "react";
import { exportUrl } from "./api";
import { DetailPanel } from "./components/DetailPanel";
import { GraphView } from "./components/GraphView";
import { ListView } from "./components/ListView";
import { ImportForm, RunForm } from "./components/Sources";
import { type Lang, translator } from "./i18n";
import type { TraceView } from "./types";

export default function App({ initialLang = "nl" as Lang }) {
  const [lang, setLang] = useState<Lang>(initialLang);
  const [trace, setTrace] = useState<TraceView | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [view, setView] = useState<"graph" | "list">("graph");
  const [error, setError] = useState<string | null>(null);
  const t = translator(lang);

  const onTrace = useCallback((tv: TraceView) => {
    setTrace(tv);
    setSelected(tv.nodes[0]?.id ?? null);
    setError(null);
  }, []);
  const onSelect = useCallback((id: string) => setSelected(id), []);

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
      </section>

      {error && <p className="error" role="alert">{t("error")}: {error}</p>}

      {trace && (
        <main>
          <div className="disclaimer" role="note">{trace.meta.disclaimer}</div>
          <div className="toolbar">
            <span>
              {trace.meta.model} · {trace.nodes.length} {t("steps")}
              {trace.meta.remote && <span className="badge">{t("remoteBadge")}</span>}
            </span>
            <div role="tablist">
              <button role="tab" aria-selected={view === "graph"} onClick={() => setView("graph")}>
                {t("graph")}
              </button>
              <button role="tab" aria-selected={view === "list"} onClick={() => setView("list")}>
                {t("list")}
              </button>
            </div>
            <span>
              {t("export")}:{" "}
              {(["json", "csv", "graphml"] as const).map((f) => (
                <a key={f} href={exportUrl(trace.id, f)} download>{f.toUpperCase()}</a>
              ))}
            </span>
          </div>
          <div className="workspace">
            {view === "graph" ? (
              <GraphView trace={trace} lang={lang} selected={selected} onSelect={onSelect}
                label={t("graph")} />
            ) : (
              <ListView trace={trace} lang={lang} selected={selected} onSelect={onSelect}
                label={t("list")} />
            )}
            <DetailPanel trace={trace} lang={lang} nodeId={selected} onSelect={onSelect} />
          </div>
          <section className="answer">
            <h2>{t("answer")}</h2>
            <p>{trace.answer}</p>
          </section>
        </main>
      )}
    </div>
  );
}
