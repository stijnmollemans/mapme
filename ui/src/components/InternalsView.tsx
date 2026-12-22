import cytoscape, { type Core } from "cytoscape";
import { type ChangeEvent, useEffect, useMemo, useRef, useState } from "react";
import { graphExportUrl, importGraph } from "../api";
import { inLanguage, type Lang, translator } from "../i18n";
import {
  featureIndex, filterGraph, layeredPositions, maxWeight, nodeLabel, strongest, tokenAt,
} from "../internals";
import type { AttrNode, InternalGraphView, TraceView } from "../types";
import { LabelsButton } from "./LabelsButton";

const COLORS: Record<AttrNode["feature_type"], string> = {
  embedding: "#e0f2fe",
  "cross layer transcoder": "#fef3c7",
  "mlp reconstruction error": "#e5e7eb",
  logit: "#dcfce7",
};

interface ImportProps {
  lang: Lang;
  trace: TraceView | null;
  onGraph: (g: InternalGraphView) => void;
  onTrace: (t: TraceView) => void;
  onError: (msg: string) => void;
}

/** File picker for a circuit-tracer JSON graph (spec-fase2 flow 1). */
export function GraphImport({ lang, trace, onGraph, onTrace, onError }: ImportProps) {
  const t = translator(lang);
  const [attach, setAttach] = useState(false);
  const [busy, setBusy] = useState(false);

  async function pick(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    try {
      const res = await importGraph(await file.text(), file.name,
        attach && trace ? trace.id : undefined);
      if (res.trace) onTrace(res.trace);
      onGraph(res);
    } catch (err) {
      onError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="graph-import">
      <label>
        {t("graphImport")}
        <input type="file" accept=".json,application/json" onChange={pick} disabled={busy} />
      </label>
      <small>{t("graphImportHint")}</small>
      {trace && (
        <label className="inline">
          <input type="checkbox" checked={attach} onChange={(e) => setAttach(e.target.checked)} />
          {t("graphAttach")}
        </label>
      )}
    </div>
  );
}

interface Props {
  view: InternalGraphView;
  lang: Lang;
  onGraph?: (g: InternalGraphView) => void;
  onError?: (msg: string) => void;
}

/** Layered, clickable attribution graph with a threshold slider (spec-fase2 G4, M5, M7). */
export function InternalsView({ view, lang, onGraph, onError }: Props) {
  const t = translator(lang);
  const container = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const [threshold, setThreshold] = useState(0.1);
  const [selected, setSelected] = useState<string | null>(null);
  const [asTable, setAsTable] = useState(false);
  const shown = useMemo(() => filterGraph(view.graph, threshold), [view, threshold]);

  useEffect(() => setSelected(null), [view.id]);

  useEffect(() => {
    if (asTable || !container.current) return;
    const pos = layeredPositions(shown);
    const max = Math.max(1e-9, maxWeight(shown.links));
    const instance = cytoscape({
      container: container.current,
      layout: { name: "preset", fit: true, padding: 30 },
      minZoom: 0.1,
      maxZoom: 3,
      wheelSensitivity: 0.3,
      elements: [
        ...shown.nodes.map((n) => ({
          data: { id: n.node_id, label: nodeLabel(shown, n), color: COLORS[n.feature_type],
                  kind: n.feature_type, target: n.is_target_logit ? "yes" : "no" },
          position: pos.get(n.node_id),
        })),
        ...shown.links.map((l, i) => ({
          data: { id: `l${i}`, source: l.source, target: l.target,
                  width: 1 + (5 * Math.abs(l.weight)) / max,
                  color: l.weight >= 0 ? "#2563eb" : "#dc2626" },
        })),
      ],
      style: [
        { selector: "node", style: {
          "background-color": "data(color)", "border-color": "#475569", "border-width": 1.5,
          label: "data(label)", "font-size": 11, "text-wrap": "wrap", "text-max-width": "120px",
          "text-valign": "center", "text-halign": "center", width: 120, height: 42,
          shape: "round-rectangle" } },
        { selector: "node[kind = 'mlp reconstruction error']", style: { "border-style": "dashed" } },
        { selector: "node[target = 'yes']", style: { "border-width": 4, "border-color": "#15803d" } },
        { selector: "node:selected", style: { "border-width": 5, "border-color": "#1d4ed8" } },
        { selector: "edge", style: {
          width: "data(width)", "line-color": "data(color)", "target-arrow-color": "data(color)",
          "target-arrow-shape": "triangle", "curve-style": "bezier", opacity: 0.7 } },
        { selector: ".faded", style: { opacity: 0.12 } },
      ],
    });
    instance.on("tap", "node", (evt) => setSelected(evt.target.id()));
    cy.current = instance;
    return () => instance.destroy();
  }, [shown, asTable]);

  useEffect(() => {
    const instance = cy.current;
    if (!instance || asTable) return;
    instance.elements().unselect().removeClass("faded");
    if (!selected) return;
    const node = instance.getElementById(selected);
    if (node.empty()) return;
    node.select();
    instance.elements().not(node.closedNeighborhood()).addClass("faded");
  }, [selected, shown, asTable]);

  const node = view.graph.nodes.find((n) => n.node_id === selected);
  const byId = new Map(view.graph.nodes.map((n) => [n.node_id, n]));
  const name = (id: string) => {
    const n = byId.get(id);
    return n ? nodeLabel(view.graph, n) : id;
  };
  const pct = (x: number) => `${Math.round(x * 100)}%`;

  return (
    <div className="internals">
      <div className="disclaimer" role="note">
        {inLanguage(view.disclaimer, lang)}
        {view.unexplained !== null && <> {t("unexplained")}: <strong>{pct(view.unexplained)}</strong>.</>}
        {" "}{t("transcoders")}: {view.graph.metadata.transcoder_list.join(", ") || view.graph.metadata.scan}
      </div>
      <div className="internals-bar">
        <span>
          {t("target")}: <strong>{view.target.token ? JSON.stringify(view.target.token) : t("hiddenToken")}</strong>
          {" "}({t("position")} {view.target.position})
        </span>
        <label className="inline">
          {t("threshold")}
          <input type="range" min={0} max={0.9} step={0.05} value={threshold}
            aria-valuetext={pct(threshold)}
            onChange={(e) => setThreshold(Number(e.target.value))} />
          {pct(threshold)}
        </label>
        <span>{shown.nodes.length} {t("nodes")} · {shown.links.length} {t("links")}</span>
        <label className="inline">
          <input type="checkbox" checked={asTable} onChange={(e) => setAsTable(e.target.checked)} />
          {t("asTable")}
        </label>
        {onGraph && onError && (
          <LabelsButton view={view} lang={lang} onGraph={onGraph} onError={onError} />
        )}
        <span className="export">
          {t("export")}:
          {(["json", "graphml", "csv"] as const).map((f) => (
            <a key={f} href={graphExportUrl(view.id, f)} download>
              {f === "json" ? "JSON" : f === "csv" ? "CSV" : "GraphML"}
            </a>
          ))}
        </span>
      </div>
      <div className="workspace">
        {asTable ? (
          <table className="links-table" aria-label={t("internals")}>
            <thead><tr><th>{t("from")}</th><th>{t("to")}</th><th>{t("weight")}</th></tr></thead>
            <tbody>
              {[...shown.links].sort((a, b) => Math.abs(b.weight) - Math.abs(a.weight)).map((l, i) => (
                <tr key={i}>
                  <td><button type="button" className="link" onClick={() => setSelected(l.source)}>{name(l.source)}</button></td>
                  <td><button type="button" className="link" onClick={() => setSelected(l.target)}>{name(l.target)}</button></td>
                  <td>{l.weight.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div ref={container} className="graph layered" role="img" aria-label={t("internals")} />
        )}
        <aside className="details">
          {!node ? <p>{t("selectFeature")}</p> : (
            <>
              <h2>{nodeLabel(view.graph, node)}</h2>
              <dl>
                <dt>{t("kind")}</dt><dd>{t(`ft_${node.feature_type.replace(/ /g, "_")}` as never)}</dd>
                <dt>{t("layer")}</dt><dd>{node.layer}</dd>
                <dt>{t("position")}</dt><dd>{node.ctx_idx} · {tokenAt(view.graph, node.ctx_idx)}</dd>
                {node.feature_type === "cross layer transcoder" && (
                  <><dt>{t("feature")}</dt><dd>{featureIndex(node)}</dd></>
                )}
                {node.activation !== null && <><dt>{t("activation")}</dt><dd>{node.activation}</dd></>}
                {node.influence !== null && <><dt>{t("influence")}</dt><dd>{node.influence}</dd></>}
              </dl>
              {(["in", "out"] as const).map((dir) => (
                <section key={dir}>
                  <h3>{t(dir === "in" ? "strongestIn" : "strongestOut")}</h3>
                  <ul>
                    {strongest(view.graph, node.node_id, dir).map((l, i) => {
                      const other = dir === "in" ? l.source : l.target;
                      return (
                        <li key={i}>
                          <button type="button" className="link" onClick={() => setSelected(other)}>
                            {name(other)}
                          </button>{" "}({l.weight.toFixed(3)})
                        </li>
                      );
                    })}
                  </ul>
                </section>
              ))}
            </>
          )}
        </aside>
      </div>
    </div>
  );
}
