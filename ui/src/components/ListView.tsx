import { type KeyboardEvent, useEffect, useRef } from "react";
import { flags, typeStyle } from "../graph";
import { NODE_LABELS, type Lang } from "../i18n";
import type { TraceView } from "../types";

interface Props {
  trace: TraceView;
  lang: Lang;
  selected: string | null;
  onSelect: (id: string) => void;
  label: string;
  /** Steps that match the filter; null shows all. */
  matches?: Set<string> | null;
}

/** Accessible alternative to the graph (spec N5): an ordered list operable with the keyboard. */
export function ListView({ trace, lang, selected, onSelect, label, matches = null }: Props) {
  const nodes = matches ? trace.nodes.filter((n) => matches.has(n.id)) : trace.nodes;
  const ids = nodes.map((n) => n.id);
  const flagged = new Set((trace.signals ?? []).map((s) => s.node_id));

  // Keep the selected step in view, also when it was chosen elsewhere (signals, previous/next).
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    list.current?.querySelector(".selected")?.scrollIntoView?.({ block: "nearest" });
  }, [selected]);

  function onKeyDown(e: KeyboardEvent<HTMLOListElement>) {
    const index = selected ? ids.indexOf(selected) : -1;
    const next = e.key === "ArrowDown" ? index + 1 : e.key === "ArrowUp" ? index - 1 : null;
    if (next === null) return;
    e.preventDefault();
    const id = ids[Math.max(0, Math.min(ids.length - 1, next))];
    if (id) onSelect(id);
  }

  return (
    <ol
      ref={list}
      className="steps"
      role="listbox"
      aria-label={label}
      tabIndex={0}
      aria-activedescendant={selected && ids.includes(selected) ? `step-${selected}` : undefined}
      onKeyDown={onKeyDown}
    >
      {nodes.map((n) => (
        <li
          key={n.id}
          value={trace.nodes.indexOf(n) + 1}
          id={`step-${n.id}`}
          role="option"
          aria-selected={n.id === selected}
          className={n.id === selected ? "selected" : undefined}
          style={typeStyle(n.type)}
          onClick={() => onSelect(n.id)}
        >
          <span className="step-number">{trace.nodes.indexOf(n) + 1}</span>
          <strong>{NODE_LABELS[lang][n.type]}{flags(n.annotations, lang)}{flagged.has(n.id) && " ⚠"}</strong> {n.summary}
        </li>
      ))}
    </ol>
  );
}
