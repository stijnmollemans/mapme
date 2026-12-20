import type { EdgeType, NodeType } from "./types";

export type Lang = "nl" | "en";

const nl = {
  title: "MapMe",
  tagline: "De gedachtengang van open-weight modellen, doorklikbaar.",
  import: "Trace importeren",
  importHint: "Plak modeluitvoer (met <think>-tags, Harmony, of JSON van Ollama/OpenAI).",
  prompt: "Vraag",
  importButton: "Inlezen",
  run: "Model draaien",
  adapter: "Bron",
  server: "Server-URL (leeg = standaard lokaal)",
  model: "Model",
  thinking: "Redeneren",
  runButton: "Start",
  remoteConsent: "Ik geef toestemming om een externe server te gebruiken",
  remoteWarning: "Externe server: je vraag en het antwoord verlaten je computer.",
  apiKey: "API-sleutel (optioneel, wordt niet opgeslagen)",
  streaming: "Model denkt na…",
  chars: "tekens redenering ontvangen",
  rawHidden: "De ruwe redeneertekst wordt niet getoond; je ziet samenvattingen per stap.",
  graph: "Graaf",
  list: "Lijst",
  answer: "Antwoord",
  details: "Details",
  selectNode: "Kies een stap in de graaf of de lijst.",
  type: "Type",
  summary: "Samenvatting",
  summarySource: "Samenvatting gemaakt door",
  heuristic: "heuristiek (ingekorte eerste zin)",
  modelSource: "lokaal model",
  relations: "Relaties",
  none: "geen",
  export: "Exporteren",
  remoteBadge: "extern",
  error: "Fout",
  language: "Taal",
  steps: "stappen",
} as const;

export type Key = keyof typeof nl;

const en: Record<Key, string> = {
  title: "MapMe",
  tagline: "The reasoning of open-weight models, clickable.",
  import: "Import trace",
  importHint: "Paste model output (with <think> tags, Harmony, or Ollama/OpenAI JSON).",
  prompt: "Question",
  importButton: "Read",
  run: "Run model",
  adapter: "Source",
  server: "Server URL (empty = local default)",
  model: "Model",
  thinking: "Reasoning",
  runButton: "Start",
  remoteConsent: "I agree to use an external server",
  remoteWarning: "External server: your question and the answer leave your computer.",
  apiKey: "API key (optional, not stored)",
  streaming: "Model is thinking…",
  chars: "characters of reasoning received",
  rawHidden: "Raw reasoning text is not shown; you see a summary per step.",
  graph: "Graph",
  list: "List",
  answer: "Answer",
  details: "Details",
  selectNode: "Pick a step in the graph or the list.",
  type: "Type",
  summary: "Summary",
  summarySource: "Summary made by",
  heuristic: "heuristic (shortened first sentence)",
  modelSource: "local model",
  relations: "Relations",
  none: "none",
  export: "Export",
  remoteBadge: "external",
  error: "Error",
  language: "Language",
  steps: "steps",
};

export const NODE_LABELS: Record<Lang, Record<NodeType, string>> = {
  nl: { rephrase: "Herformulering", assumption: "Aanname", derivation: "Afleiding",
        check: "Controle", correction: "Correctie", tangent: "Zijspoor", conclusion: "Conclusie" },
  en: { rephrase: "Rephrase", assumption: "Assumption", derivation: "Derivation",
        check: "Check", correction: "Correction", tangent: "Tangent", conclusion: "Conclusion" },
};

export const EDGE_LABELS: Record<Lang, Record<EdgeType, string>> = {
  nl: { follows_from: "volgt uit", corrects: "corrigeert", rejects: "verwerpt",
        alternative_to: "alternatief voor", refers_to: "controleert" },
  en: { follows_from: "follows from", corrects: "corrects", rejects: "rejects",
        alternative_to: "alternative to", refers_to: "checks" },
};

export const STRINGS: Record<Lang, Record<Key, string>> = { nl, en };

export function translator(lang: Lang) {
  return (key: Key) => STRINGS[lang][key];
}
