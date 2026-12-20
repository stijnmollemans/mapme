import type { KeyboardEvent } from "react";
import { flags, NODE_COLORS } from "../graph";
import { NODE_LABELS, type Lang } from "../i18n";
import type { TraceView } from "../types";

interface Props {
  trace: TraceView;
  lang: Lang;
  selected: string | null;
  onSelect: (id: string) => void;
  label: string;
}

/** Accessible alternative to the graph (spec N5): an ordered list operable with the keyboard. */
export function ListView({ trace, lang, selected, onSelect, label }: Props) {
  const ids = trace.nodes.map((n) => n.id);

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
      className="steps"
      role="listbox"
      aria-label={label}
      tabIndex={0}
      aria-activedescendant={selected ? `step-${selected}` : undefined}
      onKeyDown={onKeyDown}
    >
      {trace.nodes.map((n) => (
        <li
          key={n.id}
          id={`step-${n.id}`}
          role="option"
          aria-selected={n.id === selected}
          className={n.id === selected ? "selected" : undefined}
          style={{ borderLeftColor: NODE_COLORS[n.type] }}
          onClick={() => onSelect(n.id)}
        >
          <strong>{NODE_LABELS[lang][n.type]}{flags(n.annotations, lang)}</strong> {n.summary}
        </li>
      ))}
    </ol>
  );
}
