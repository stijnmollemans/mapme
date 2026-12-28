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
  comparison: (s) => `Vergelijking klopt niet: ${s.expression} (het is ${s.expected})`,
  equation: (s) => `Volgt niet uit de vorige stap: ${s.expression} (verwacht ${s.expected})`,
  misquoted: (s) => `Cijfer verkeerd overgenomen: ${s.expression} in plaats van ${s.expected}`,
  tool_error: () => "De tool gaf een fout terug",
  no_result: () => "Van deze toolaanroep staat geen resultaat in het gesprek",
  model_doubt: (s) => `Volgens ${s.model} klopt deze stap niet: ${s.reason}`,
};

const EN: Record<Signal["kind"], Describe> = {
  arithmetic: (s) => `Calculation is wrong: ${s.expression} (expected ${s.expected})`,
  answer_mismatch: (s) => `Outcome ${s.expected} of this conclusion is not in the answer`,
  revised: (s, other) => `Outcome ${s.expected} is revised later in ${other}`,
  repeated: (s, other) => `Repeats ${other} (${s.count}×)`,
  open_doubt: () => "The reasoning ends on a correction or tangent, without a conclusion",
  no_answer: () => "There is no answer: the output may have been cut off",
  unsourced: (s) => `The figure ${s.expected} is not in the question or the reasoning`,
  comparison: (s) => `Comparison is wrong: ${s.expression} (it is ${s.expected})`,
  equation: (s) => `Does not follow from the step before: ${s.expression} (expected ${s.expected})`,
  misquoted: (s) => `Figure copied wrongly: ${s.expression} instead of ${s.expected}`,
  tool_error: () => "The tool gave back an error",
  no_result: () => "The conversation holds no result for this tool call",
  model_doubt: (s) => `According to ${s.model} this step is wrong: ${s.reason}`,
};

const FR: Record<Signal["kind"], Describe> = {
  arithmetic: (s) => `Calcul incorrect : ${s.expression} (attendu ${s.expected})`,
  answer_mismatch: (s) => `Le résultat ${s.expected} de cette conclusion n'est pas dans la réponse`,
  revised: (s, other) => `Le résultat ${s.expected} est revu plus tard, à l'${other}`,
  repeated: (s, other) => `Répète l'${other} (${s.count}×)`,
  open_doubt: () => "Le raisonnement se termine par une correction ou une digression, sans conclusion",
  no_answer: () => "Il n'y a pas de réponse : la sortie a peut-être été coupée",
  unsourced: (s) => `Le nombre ${s.expected} ne figure ni dans la question ni dans le raisonnement`,
  comparison: (s) => `Comparaison incorrecte : ${s.expression} (en fait ${s.expected})`,
  equation: (s) => `Ne découle pas de l'étape précédente : ${s.expression} (attendu ${s.expected})`,
  misquoted: (s) => `Nombre mal recopié : ${s.expression} au lieu de ${s.expected}`,
  tool_error: () => "L'outil a renvoyé une erreur",
  no_result: () => "La conversation ne contient pas de résultat pour cet appel d'outil",
  model_doubt: (s) => `Selon ${s.model}, cette étape est fausse : ${s.reason}`,
};

const DESCRIBE: Record<Lang, typeof NL> = { nl: NL, en: EN, fr: FR };
const STEP: Record<Lang, string> = { nl: "stap", en: "step", fr: "étape" };

export const stepNumber = (trace: TraceView, id: string) =>
  trace.nodes.findIndex((n) => n.id === id) + 1;

export function describeSignal(s: Signal, trace: TraceView, lang: Lang): string {
  const other = s.related ? `${STEP[lang]} ${stepNumber(trace, s.related)}` : "";
  return DESCRIBE[lang][s.kind](s, other);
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
        const text = fold([n.summary, n.tool?.name ?? "", ...n.annotations.map((a) => a.text)].join(" "));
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
