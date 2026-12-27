import { useEffect, useRef, useState, type FormEvent } from "react";
import { fetchRawText, patchNode } from "../api";
import { AGENT_TYPES, NODE_TYPES } from "../compare";
import { isAgentRun, relationsOf, trailOf, typeName, typeStyle } from "../graph";
import { BASIS_LABELS, EDGE_LABELS, LABEL_NAMES, NODE_LABELS, type Lang, translator } from "../i18n";
import { describeSignal, signalsOf } from "../signals";
import type { Annotation, NodeType, TraceView } from "../types";
import { BranchPanel } from "./BranchPanel";
import { Icon } from "./Icon";
import { StepInfluence } from "./StepInfluence";

interface Props {
  trace: TraceView;
  lang: Lang;
  nodeId: string | null;
  onSelect: (id: string) => void;
  onTrace: (t: TraceView) => void;
  onError: (msg: string) => void;
  /** Traces of this session, to list the variants of a step. */
  history?: TraceView[];
  onVariant?: (t: TraceView) => void;
}

type RawState = { step: "hidden" } | { step: "confirm" } | { step: "shown"; text: string };
const LABELS = ["error", "crucial", "doubtful"] as const;

export function DetailPanel({ trace, lang, nodeId, onSelect, onTrace, onError, history = [], onVariant }: Props) {
  const t = translator(lang);
  const node = trace.nodes.find((n) => n.id === nodeId);
  const [raw, setRaw] = useState<RawState>({ step: "hidden" });
  const [note, setNote] = useState("");
  const [label, setLabel] = useState<Annotation["label"]>(null);

  // Raw text is never carried over to another step (spec N3).
  useEffect(() => {
    setRaw({ step: "hidden" });
    setNote("");
    setLabel(null);
  }, [nodeId, trace.id]);

  // A screen reader hears a step that was chosen outside the list; the list reads its own steps.
  const [announced, setAnnounced] = useState("");
  const announcedStep = useRef(nodeId);
  useEffect(() => {
    if (!node || announcedStep.current === nodeId) return;
    announcedStep.current = nodeId;
    const inList = document.activeElement?.getAttribute("role") === "listbox";
    setAnnounced(inList ? "" : [
      `${t("stepWord")} ${trace.nodes.indexOf(node) + 1} ${t("of")} ${trace.nodes.length}`,
      `${typeName(node, lang)}: ${node.summary}`,
      ...signalsOf(trace, node.id).map((s) => describeSignal(s, trace, lang)),
    ].join(", "));
  }, [nodeId]);

  if (!node) return <aside className="details"><p>{t("selectNode")}</p></aside>;
  const current = node;
  const index = trace.nodes.indexOf(current) + 1;
  const relations = relationsOf(trace, current.id)
    .filter((r) => r.outgoing || r.basis !== "order"); // "comes before" says nothing about this step
  const trail = trailOf(trace, current.id);
  const signals = signalsOf(trace, current.id);
  const agentRun = isAgentRun(trace);
  const fixedType = AGENT_TYPES.includes(current.type);

  async function save(patch: { type?: NodeType; annotations?: Annotation[] }) {
    try {
      onTrace(await patchNode(trace.id, current.id, patch));
    } catch (err) {
      onError((err as Error).message);
    }
  }

  async function addNote(e: FormEvent) {
    e.preventDefault();
    if (!note.trim() && !label) return;
    await save({ annotations: [...current.annotations, { text: note.trim(), label }] });
    setNote("");
    setLabel(null);
  }

  async function showRaw() {
    try {
      setRaw({ step: "shown", text: await fetchRawText(trace.id, current.id) });
    } catch (err) {
      onError((err as Error).message);
      setRaw({ step: "hidden" });
    }
  }

  return (
    <aside className="details" style={typeStyle(current.type)}>
      <p className="visually-hidden" role="status">{announced}</p>
      <div className="details-head">
        <h2>{t("details")}: {index}/{trace.nodes.length}</h2>
        <button type="button" className="icon-button" aria-label={t("previousStep")} title={t("previousStep")}
          disabled={index === 1} onClick={() => onSelect(trace.nodes[index - 2]!.id)}>
          <Icon name="previous" />
        </button>
        <button type="button" className="icon-button" aria-label={t("nextStep")} title={t("nextStep")}
          disabled={index === trace.nodes.length} onClick={() => onSelect(trace.nodes[index]!.id)}>
          <Icon name="next" />
        </button>
      </div>
      <p className="step-summary">{current.summary}</p>
      {signals.length > 0 && (
        <ul className="step-signals" aria-label={t("signals")}>
          {signals.map((s, i) => <li key={i}>⚠ {describeSignal(s, trace, lang)}</li>)}
        </ul>
      )}
      <dl>
        <dt>{fixedType ? t("type") : <label htmlFor="node-type">{t("type")}</label>}</dt>
        <dd>
          {fixedType ? NODE_LABELS[lang][current.type] : (
            <select id="node-type" aria-label={t("correctType")} value={current.type}
              onChange={(e) => save({ type: e.target.value as NodeType })}>
              {NODE_TYPES.filter((type) => !AGENT_TYPES.includes(type)).map((type) => (
                <option key={type} value={type}>{NODE_LABELS[lang][type]}</option>
              ))}
            </select>
          )}
        </dd>
        {current.turn !== undefined && (
          <>
            <dt>{t("turn")}</dt>
            <dd>{current.turn}</dd>
          </>
        )}
        {current.role && (
          <>
            <dt>{t("writtenBy")}</dt>
            <dd>{t(`role_${current.role}`)}</dd>
          </>
        )}
        {current.tool && (
          <>
            <dt>{t("tool")}</dt>
            <dd><code>{current.tool.name}</code></dd>
          </>
        )}
        {current.position !== undefined && (
          <>
            <dt>{t("place")}</dt>
            <dd>{Math.round(current.position * 100)}% {t(agentRun ? "ofConversation" : "ofReasoning")} · ≈ {current.tokens_estimate} tokens</dd>
          </>
        )}
        <dt>{t("summarySource")}</dt>
        <dd>
          {current.tool ? t("shortened") : current.summary_source === "model" ? t("modelSource") : t("heuristic")}
        </dd>
        <dt>{t("relations")}</dt>
        <dd>
          {relations.length === 0 ? t("none") : (
            <ul>
              {relations.map((r) => {
                const other = r.outgoing ? r.target : r.source;
                const n = trace.nodes.findIndex((x) => x.id === other) + 1;
                const name = r.basis === "order" ? t("comesAfter") : EDGE_LABELS[lang][r.type];
                return (
                  <li key={`${r.source}-${r.target}-${r.type}`}>
                    {r.outgoing ? name : `← ${name}`}{" "}
                    <button type="button" className="link" onClick={() => onSelect(other)}>
                      #{n}
                    </button>
                    {r.basis && (
                      <span className="basis"> ({[BASIS_LABELS[lang][r.basis], r.on?.join(", ")].filter(Boolean).join(" ")})</span>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </dd>
        {trail.length > 1 && (
          <>
            <dt title={t("trailHint")}>{t("trail")}</dt>
            <dd className="trail-steps">
              {trail.map((id) => (
                <button key={id} type="button" className="link" onClick={() => onSelect(id)}>
                  #{trace.nodes.findIndex((n) => n.id === id) + 1}
                </button>
              ))}
            </dd>
          </>
        )}
        <dt className="wide">{t("annotations")}</dt>
        <dd className="wide">
          {current.annotations.length === 0 ? t("none") : (
            <ul className="annotations">
              {current.annotations.map((a, i) => (
                <li key={i}>
                  {a.label && <span className={`tag tag-${a.label}`}>{LABEL_NAMES[lang][a.label]}</span>}{" "}
                  {a.text}{" "}
                  <button type="button" className="link" onClick={() =>
                    save({ annotations: current.annotations.filter((_, j) => j !== i) })}>
                    {t("remove")}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <form onSubmit={addNote} className="note-form">
            <label>
              {t("noteText")}
              <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
            </label>
            <label>
              {t("label")}
              <select value={label ?? ""} onChange={(e) =>
                setLabel((e.target.value || null) as Annotation["label"])}>
                <option value="">{t("noLabel")}</option>
                {LABELS.map((l) => <option key={l} value={l}>{LABEL_NAMES[lang][l]}</option>)}
              </select>
            </label>
            <button type="submit" disabled={!note.trim() && !label}>{t("addNote")}</button>
          </form>
        </dd>
      </dl>

      {trace.has_raw && !agentRun && trace.prompt.trim() && onVariant && (
        <BranchPanel key={trace.id} trace={trace} nodeId={current.id} history={history} lang={lang}
          onVariant={onVariant} onOpen={onTrace} onError={onError} />
      )}

      {!agentRun && (trace.has_raw || trace.internals?.step_influence[current.id]) && (
        <StepInfluence key={`${trace.id}:${current.id}`} trace={trace} nodeId={current.id}
          lang={lang} onSelect={onSelect} onTrace={onTrace} onError={onError} />
      )}

      {trace.has_raw && raw.step === "hidden" && (
        <>
          <p className="note">{t("rawHidden")}</p>
          <button type="button" onClick={() => setRaw({ step: "confirm" })}>{t("showRaw")}</button>
        </>
      )}
      {raw.step === "confirm" && (
        <div className="warning" role="alertdialog" aria-labelledby="raw-title">
          <h3 id="raw-title">{t("rawWarningTitle")}</h3>
          <p>{t("rawWarning")}</p>
          <button type="button" onClick={showRaw}>{t("rawConfirm")}</button>{" "}
          <button type="button" onClick={() => setRaw({ step: "hidden" })}>{t("cancel")}</button>
        </div>
      )}
      {raw.step === "shown" && (
        <section className="raw" aria-label={t("rawText")}>
          <h3>{t("rawText")}</h3>
          <pre>{raw.text}</pre>
          <button type="button" onClick={() => setRaw({ step: "hidden" })}>{t("hideRaw")}</button>
        </section>
      )}
    </aside>
  );
}
