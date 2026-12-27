import cytoscape, { type Core } from "cytoscape";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  CENTER_ID, collapsePhases, phaseId, phasesOf, phaseTitle, toSpiderElements,
} from "../graph";
import { type Lang, translator } from "../i18n";
import { Icon } from "./Icon";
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

/** Below this zoom the 13 px labels are too small to read; a chosen step is then brought closer. */
const READABLE = 0.5;

/** Spider diagram: the question in the centre, the reasoning steps around it. */
export function GraphView({ trace, lang, selected, onSelect, label, matches = null }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  /** Zoom and position, kept when the same picture is redrawn (note added, language changed). */
  const viewport = useRef<{ key: string; zoom: number; pan: { x: number; y: number } } | null>(null);
  /** The step that was selected when the trace opened: shown without fading or zooming. */
  const opening = useRef<{ trace: string; step: string | null } | null>(null);
  const lastSelected = useRef<string | null>(null);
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
  const byTurn = phases[0]?.kind === "turn";

  useEffect(() => {
    if (!container.current) return;
    const tr = translator(lang);
    const elements = collapsePhases(
      toSpiderElements(trace, lang, tr("prompt")),
      phases,
      collapsed,
      (p) => `${phaseTitle(p, lang)}\n${p.nodeIds.length} ${tr("steps")}${p.nodeIds.some((id) => signalsOf(trace, id).length) ? " ⚠" : ""}`,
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
            shape: "round-rectangle",
            "corner-radius": "18px",
            "font-family": "system-ui, sans-serif",
            "background-color": "data(color)",
            "border-color": "data(border)",
            "border-width": 2,
            label: "data(label)",
            "text-wrap": "wrap",
            "text-max-width": "178px",
            "text-valign": "center",
            "text-halign": "center",
            "font-size": 13,
            "line-height": 1.25,
            color: "#111827",
            width: 204,
            height: 116,
            "transition-property": "opacity, border-width",
            "transition-duration": 150,
          },
        },
        {
          selector: "node[type = 'prompt']",
          style: {
            shape: "ellipse",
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
        { selector: "node[type = 'conclusion']", style: { "border-width": 4, "font-weight": "bold" } },
        { selector: "node[type = 'correction']", style: { "border-style": "dashed" } },
        { selector: "node:selected", style: { "border-width": 5, "border-color": "#1e3a8a",
            "overlay-opacity": 0, "outline-width": 6, "outline-color": "#c7d5f7", "outline-offset": 1 } },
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
        { selector: "edge[type = 'result_of']", style: { "line-color": "#0e7490", "target-arrow-color": "#0e7490" } },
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
    const key = `${trace.id}:${[...collapsed].sort().join()}`;
    if (viewport.current?.key === key) instance.viewport(viewport.current);
    cy.current = instance;
    return () => {
      viewport.current = { key, zoom: instance.zoom(), pan: { ...instance.pan() } };
      instance.destroy();
    };
  }, [trace, lang, onSelect, phases, collapsed]);

  useEffect(() => {
    const instance = cy.current;
    if (!instance) return;
    instance.elements().unselect().removeClass("faded influential");
    if (opening.current?.trace !== trace.id) opening.current = { trace: trace.id, step: selected };
    const chosen = selected !== opening.current.step;
    if (chosen) opening.current.step = null; // from now on every selection counts, also the first step
    const moved = lastSelected.current !== selected;
    lastSelected.current = selected;
    const target = selected ? instance.getElementById(selected) : instance.collection();
    if (chosen && moved && target.nonempty() && instance.zoom() < READABLE) {
      const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      instance.animate({ zoom: 0.8, center: { eles: target } }, { duration: still ? 0 : 250 });
    }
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
    if (!chosen) return;
    const influential = influentialSteps(trace, selected).reduce(
      (acc, id) => acc.union(instance.getElementById(id)), instance.collection(),
    );
    influential.addClass("influential");
    // Highlight the selected step, its neighbours, the centre and influential steps; fade the rest.
    const keep = node.closedNeighborhood().union(instance.getElementById(CENTER_ID)).union(influential);
    instance.elements().not(keep).addClass("faded");
  }, [selected, trace, collapsed, matches]);

  function zoom(factor: number) {
    const instance = cy.current;
    if (!instance) return;
    instance.zoom({ level: instance.zoom() * factor,
                    renderedPosition: { x: instance.width() / 2, y: instance.height() / 2 } });
  }

  return (
    <div className="graph-wrap">
      {phases.length > 1 && (
        <div className="phase-bar" role="group" aria-label={t(byTurn ? "turns" : "phases")}
          title={t(byTurn ? "turnHint" : "phaseHint")}>
          <span>{t(byTurn ? "turns" : "phases")}:</span>
          {shownPhases.map((p) => (
            <button key={p.index} type="button" aria-pressed={collapsed.has(p.index)}
              onClick={() => toggle(p.index)}>
              {phaseTitle(p, lang)} ({p.nodeIds.length})
            </button>
          ))}
          {phases.length > MAX_PHASE_BUTTONS && (
            <button type="button" className="more" aria-expanded={allPhases}
              onClick={() => setAllPhases((v) => !v)}>
              {allPhases ? t(byTurn ? "fewerTurns" : "fewerPhases")
                : `+${phases.length - MAX_PHASE_BUTTONS} ${t(byTurn ? "moreTurns" : "morePhases")}`}
            </button>
          )}
          <button type="button" onClick={() => setCollapsed(new Set(phases.map((p) => p.index)))}>
            {t("collapseAll")}
          </button>
          <button type="button" onClick={() => setCollapsed(new Set())}>{t("expandAll")}</button>
        </div>
      )}
      <p className="visually-hidden">{t("graphInList")}</p>
      <div className="graph-stage">
        <div ref={container} className="graph" role="img" aria-label={label} />
        <div className="zoom">
          <button type="button" aria-label={t("zoomIn")} title={t("zoomIn")} onClick={() => zoom(1.3)}>
            <Icon name="plus" />
          </button>
          <button type="button" aria-label={t("zoomOut")} title={t("zoomOut")} onClick={() => zoom(1 / 1.3)}>
            <Icon name="minus" />
          </button>
          <button type="button" aria-label={t("zoomFit")} title={t("zoomFit")}
            onClick={() => cy.current?.fit(undefined, 40)}>
            <Icon name="fit" />
          </button>
        </div>
      </div>
    </div>
  );
}
