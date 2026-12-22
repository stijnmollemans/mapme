import type { Lang } from "./i18n";
import type { NodeType, Signal, TraceView } from "./types";

type Describe = (s: Signal, other: string) => string;

const NL: Record<Signal["kind"], Describe> = {
  arithmetic: (s) => `Berekening klopt niet: ${s.expression} (verwacht ${s.expected})`,
  answer_mismatch: (s) => `Uitkomst ${s.expected} van deze conclusie staat niet in het antwoord`,
  revised: (s, other) => `Uitkomst ${s.expected} is later herzien in ${other}`,
  repeated: (s, other) => `Herhaalt ${other} (${s.count}×)`,
  open_doubt: () => "De redenering eindigt op een correctie of zijspoor, zonder conclusie",
  no_answer: () => "Er is geen antwoord: de uitvoer is mogelijk afgebroken",
  unsourced: (s) => `Het getal ${s.expected} staat niet in de vraag of de redenering`,
};

const EN: Record<Signal["kind"], Describe> = {
  arithmetic: (s) => `Calculation is wrong: ${s.expression} (expected ${s.expected})`,
  answer_mismatch: (s) => `Outcome ${s.expected} of this conclusion is not in the answer`,
  revised: (s, other) => `Outcome ${s.expected} is revised later in ${other}`,
  repeated: (s, other) => `Repeats ${other} (${s.count}×)`,
  open_doubt: () => "The reasoning ends on a correction or tangent, without a conclusion",
  no_answer: () => "There is no answer: the output may have been cut off",
  unsourced: (s) => `The figure ${s.expected} is not in the question or the reasoning`,
};

export const stepNumber = (trace: TraceView, id: string) =>
  trace.nodes.findIndex((n) => n.id === id) + 1;

export function describeSignal(s: Signal, trace: TraceView, lang: Lang): string {
  const other = s.related ? `${lang === "nl" ? "stap" : "step"} ${stepNumber(trace, s.related)}` : "";
  return (lang === "nl" ? NL : EN)[s.kind](s, other);
}

export const signalsOf = (trace: TraceView, nodeId: string): Signal[] =>
  (trace.signals ?? []).filter((s) => s.node_id === nodeId);

export interface StepFilter {
  text: string;
  type: NodeType | "";
  only: "" | "signals" | "notes";
}

export const NO_FILTER: StepFilter = { text: "", type: "", only: "" };

const fold = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

/** Ids of the steps that match, or null when nothing is filtered. Searches summaries and notes only (N3). */
export function matchingSteps(trace: TraceView, f: StepFilter): Set<string> | null {
  const words = fold(f.text).split(/\s+/).filter(Boolean);
  if (words.length === 0 && !f.type && !f.only) return null;
  const flagged = new Set((trace.signals ?? []).map((s) => s.node_id));
  return new Set(
    trace.nodes
      .filter((n) => {
        const text = fold([n.summary, ...n.annotations.map((a) => a.text)].join(" "));
        return (
          words.every((w) => text.includes(w)) &&
          (!f.type || n.type === f.type) &&
          (f.only !== "signals" || flagged.has(n.id)) &&
          (f.only !== "notes" || n.annotations.length > 0)
        );
      })
      .map((n) => n.id),
  );
}
