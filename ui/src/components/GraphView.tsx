import cytoscape, { type Core } from "cytoscape";
import { useEffect, useRef } from "react";
import { toElements } from "../graph";
import type { Lang } from "../i18n";
import type { TraceView } from "../types";

interface Props {
  trace: TraceView;
  lang: Lang;
  selected: string | null;
  onSelect: (id: string) => void;
  label: string;
}

export function GraphView({ trace, lang, selected, onSelect, label }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);

  useEffect(() => {
    if (!container.current) return;
    const instance = cytoscape({
      container: container.current,
      elements: toElements(trace, lang),
      layout: { name: "breadthfirst", directed: true, spacingFactor: 1.1 },
      wheelSensitivity: 0.3,
      style: [
        {
          selector: "node",
          style: {
            shape: "round-rectangle",
            "background-color": "data(color)",
            label: "data(label)",
            "text-wrap": "wrap",
            "text-max-width": "200px",
            "text-valign": "center",
            "font-size": 11,
            color: "#111827",
            width: 220,
            height: 64,
            "border-width": 1,
            "border-color": "#6b7280",
          },
        },
        { selector: "node[type = 'correction']", style: { "border-style": "dashed", "border-width": 2 } },
        { selector: "node:selected", style: { "border-width": 4, "border-color": "#1d4ed8" } },
        {
          selector: "edge",
          style: {
            width: 1.5,
            "curve-style": "bezier",
            "target-arrow-shape": "triangle",
            "line-color": "#9ca3af",
            "target-arrow-color": "#9ca3af",
          },
        },
        { selector: "edge[type = 'corrects']", style: { "line-color": "#dc2626", "target-arrow-color": "#dc2626", "line-style": "dashed" } },
        { selector: "edge[type = 'alternative_to']", style: { "line-color": "#7c3aed", "target-arrow-color": "#7c3aed", "line-style": "dotted" } },
      ],
    });
    instance.on("tap", "node", (evt) => onSelect(evt.target.id()));
    cy.current = instance;
    return () => instance.destroy();
  }, [trace, lang, onSelect]);

  useEffect(() => {
    const instance = cy.current;
    if (!instance) return;
    instance.nodes().unselect();
    if (selected) instance.getElementById(selected).select();
  }, [selected]);

  return <div ref={container} className="graph" role="img" aria-label={label} />;
}
