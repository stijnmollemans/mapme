import { relationsOf } from "../graph";
import { EDGE_LABELS, NODE_LABELS, type Lang, translator } from "../i18n";
import type { TraceView } from "../types";

interface Props {
  trace: TraceView;
  lang: Lang;
  nodeId: string | null;
  onSelect: (id: string) => void;
}

export function DetailPanel({ trace, lang, nodeId, onSelect }: Props) {
  const t = translator(lang);
  const node = trace.nodes.find((n) => n.id === nodeId);
  if (!node) return <aside className="details"><p>{t("selectNode")}</p></aside>;
  const index = trace.nodes.indexOf(node) + 1;
  const relations = relationsOf(trace, node.id);
  return (
    <aside className="details" aria-live="polite">
      <h2>{t("details")}: {index}/{trace.nodes.length}</h2>
      <dl>
        <dt>{t("type")}</dt>
        <dd>{NODE_LABELS[lang][node.type]}</dd>
        <dt>{t("summary")}</dt>
        <dd>{node.summary}</dd>
        <dt>{t("summarySource")}</dt>
        <dd>{node.summary_source === "model" ? t("modelSource") : t("heuristic")}</dd>
        <dt>{t("relations")}</dt>
        <dd>
          {relations.length === 0 ? t("none") : (
            <ul>
              {relations.map((r) => {
                const other = r.outgoing ? r.target : r.source;
                const n = trace.nodes.findIndex((x) => x.id === other) + 1;
                return (
                  <li key={`${r.source}-${r.target}-${r.type}`}>
                    {r.outgoing ? EDGE_LABELS[lang][r.type] : `← ${EDGE_LABELS[lang][r.type]}`}{" "}
                    <button type="button" className="link" onClick={() => onSelect(other)}>
                      #{n}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </dd>
      </dl>
      <p className="note">{t("rawHidden")}</p>
    </aside>
  );
}
