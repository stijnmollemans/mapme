import cytoscape, { type Core } from "cytoscape";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  CENTER_ID, collapsePhases, phaseId, phaseName, phasesOf, toSpiderElements,
} from "../graph";
import { type Lang, translator } from "../i18n";
import { influentialSteps } from "../internals";
import { signalsOf } from "../signals";
import type { TraceView } from "../types";

interface Props {
  trace: TraceView;
  lang: Lang;
  selected: string | null;
  onSelect: (id: string) => void;
  label: string;
  /** Steps that match the filter; the others fade. Null when nothing is filtered. */
  matches?: Set<string> | null;
}

/** Long traces can have hundreds of phases: show a few buttons, the rest on request. */
const MAX_PHASE_BUTTONS = 12;

/** Spider diagram: the question in the centre, the reasoning steps around it. */
export function GraphView({ trace, lang, selected, onSelect, label, matches = null }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const t = translator(lang);
  const phases = useMemo(() => phasesOf(trace), [trace]);
  const [collapsed, setCollapsed] = useState<Set<number>>(new Set());
  const [allPhases, setAllPhases] = useState(false);
  useEffect(() => {
    setCollapsed(new Set());
    setAllPhases(false);
  }, [trace.id]);
  const shownPhases = allPhases ? phases : phases.slice(0, MAX_PHASE_BUTTONS);

  const toggle = (index: number) =>
    setCollapsed((c) => {
      const next = new Set(c);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  const phaseLabel = (index: number) => {
    const p = phases[index - 1];
    return `${t("phase")} ${p.index} · ${phaseName(p, lang, t("phaseStart"))}`;
  };

  useEffect(() => {
    if (!container.current) return;
    const tr = translator(lang);
    const elements = collapsePhases(
      toSpiderElements(trace, lang, tr("prompt")),
      phases,
      collapsed,
      (p) => `${tr("phase")} ${p.index} · ${phaseName(p, lang, tr("phaseStart"))}\n${p.nodeIds.length} ${tr("steps")}${p.nodeIds.some((id) => signalsOf(trace, id).length) ? " ⚠" : ""}`,
    );
    const instance = cytoscape({
      container: container.current,
      elements,
      layout: { name: "preset", fit: true, padding: 40 },
      wheelSensitivity: 0.3,
      minZoom: 0.02,
      maxZoom: 2.5,
      style: [
        {
          selector: "node",
          style: {
            shape: "ellipse",
            "background-color": "data(color)",
            "border-color": "data(border)",
            "border-width": 3,
            label: "data(label)",
            "text-wrap": "wrap",
            "text-max-width": "150px",
            "text-valign": "center",
            "text-halign": "center",
            "font-size": 13,
            "line-height": 1.25,
            color: "#111827",
            width: 190,
            height: 130,
            "transition-property": "opacity, border-width",
            "transition-duration": 150,
          },
        },
        {
          selector: "node[type = 'prompt']",
          style: {
            "background-color": "#1e3a8a",
            "border-color": "#1e3a8a",
            color: "#ffffff",
            "font-size": 14,
            "font-weight": "bold",
            width: 200,
            height: 200,
            "text-max-width": "160px",
          },
        },
        {
          selector: "node[type = 'phase']",
          style: { shape: "round-hexagon", width: 200, height: 120, "border-style": "double",
                   "border-width": 6, "font-weight": "bold" },
        },
        { selector: "node[type = 'conclusion']", style: { width: 210, height: 145, "border-width": 5 } },
        { selector: "node[type = 'correction']", style: { "border-style": "dashed" } },
        { selector: "node:selected", style: { "border-width": 7, "border-color": "#1d4ed8" } },
        {
          selector: "edge",
          style: {
            width: 2.5,
            "curve-style": "unbundled-bezier",
            "control-point-distances": [-60],
            "control-point-weights": [0.5],
            "target-arrow-shape": "triangle",
            "arrow-scale": 1.3,
            "line-color": "#64748b",
            "target-arrow-color": "#64748b",
          },
        },
        {
          selector: "edge[type = 'spoke']",
          style: {
            width: 1.5,
            "curve-style": "straight",
            "target-arrow-shape": "none",
            "line-color": "#cbd5e1",
            "line-style": "dashed",
            "line-dash-pattern": [4, 6],
          },
        },
        { selector: "edge[type = 'corrects']", style: { "line-color": "#dc2626", "target-arrow-color": "#dc2626", "line-style": "dashed" } },
        { selector: "edge[type = 'rejects']", style: { "line-color": "#b91c1c", "target-arrow-color": "#b91c1c" } },
        { selector: "edge[type = 'alternative_to']", style: { "line-color": "#7c3aed", "target-arrow-color": "#7c3aed", "line-style": "dotted" } },
        { selector: "edge[type = 'refers_to']", style: { "line-color": "#059669", "target-arrow-color": "#059669" } },
        { selector: ".faded", style: { opacity: 0.4 } },
        // spec-fase2 G5: earlier steps with strong internal influence on the selected step
        { selector: ".influential", style: { "underlay-color": "#f59e0b", "underlay-opacity": 0.45,
                                             "underlay-padding": 10 } },
      ],
    });
    instance.on("tap", "node", (evt) => {
      const id: string = evt.target.id();
      const phase = phases.find((p) => phaseId(p.index) === id);
      if (phase) toggle(phase.index);
      else if (id !== CENTER_ID) onSelect(id);
    });
    cy.current = instance;
    return () => instance.destroy();
  }, [trace, lang, onSelect, phases, collapsed]);

  useEffect(() => {
    const instance = cy.current;
    if (!instance) return;
    instance.elements().unselect().removeClass("faded influential");
    if (matches) {
      const hits = instance.nodes().filter((n) => matches.has(n.id()) || n.id() === CENTER_ID);
      instance.elements().not(hits).addClass("faded");
      if (selected) instance.getElementById(selected).select();
      return;
    }
    if (!selected) return;
    const node = instance.getElementById(selected);
    if (node.empty()) return; // inside a collapsed phase
    node.select();
    const influential = influentialSteps(trace, selected).reduce(
      (acc, id) => acc.union(instance.getElementById(id)), instance.collection(),
    );
    influential.addClass("influential");
    // Highlight the selected step, its neighbours, the centre and influential steps; fade the rest.
    const keep = node.closedNeighborhood().union(instance.getElementById(CENTER_ID)).union(influential);
    instance.elements().not(keep).addClass("faded");
  }, [selected, trace, collapsed, matches]);

  return (
    <div className="graph-wrap">
      {phases.length > 1 && (
        <div className="phase-bar" role="group" aria-label={t("phases")} title={t("phaseHint")}>
          <span>{t("phases")}:</span>
          {shownPhases.map((p) => (
            <button key={p.index} type="button" aria-pressed={collapsed.has(p.index)}
              onClick={() => toggle(p.index)}>
              {phaseLabel(p.index)} ({p.nodeIds.length})
            </button>
          ))}
          {phases.length > MAX_PHASE_BUTTONS && (
            <button type="button" className="more" aria-expanded={allPhases}
              onClick={() => setAllPhases((v) => !v)}>
              {allPhases ? t("fewerPhases") : `+${phases.length - MAX_PHASE_BUTTONS} ${t("morePhases")}`}
            </button>
          )}
          <button type="button" onClick={() => setCollapsed(new Set(phases.map((p) => p.index)))}>
            {t("collapseAll")}
          </button>
          <button type="button" onClick={() => setCollapsed(new Set())}>{t("expandAll")}</button>
        </div>
      )}
      <div ref={container} className="graph" role="img" aria-label={label} />
    </div>
  );
}
