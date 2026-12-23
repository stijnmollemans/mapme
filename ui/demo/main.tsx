import { StrictMode, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import "../src/styles.css";
import type { Lang } from "../src/i18n";
import { DATA, findExport, LANG } from "./shim";

const TEXTS: Record<Lang, Record<"title" | "about" | "choose" | "examples" | "graphs" | "close", string>> = {
  nl: {
    title: `Demo van MapMe, stand ${DATA.built}.`,
    about: "Vooraf berekend door de echte kern; er draait hier geen model. Eigen tekst inlezen kan alleen in de lokale app.",
    choose: "Kies een ander voorbeeld", examples: "Voorbeelden:", graphs: "Attributiegrafen:", close: "Sluiten",
  },
  en: {
    title: `MapMe demo, as of ${DATA.built}.`,
    about: "Computed beforehand by the real core; no model runs here. Your own text only works in the local app.",
    choose: "Choose another example", examples: "Examples:", graphs: "Attribution graphs:", close: "Close",
  },
  fr: {
    title: `Démo de MapMe, version du ${DATA.built}.`,
    about: "Calculée à l'avance par le vrai programme ; aucun modèle ne tourne ici. Vos propres textes ne fonctionnent que dans l'application locale.",
    choose: "Choisir un autre exemple", examples: "Exemples :", graphs: "Graphes d'attribution :", close: "Fermer",
  },
};
const text = TEXTS[LANG];
const labelOf = (x: { label: string; label_en: string; label_fr: string }) =>
  ({ nl: x.label, en: x.label_en, fr: x.label_fr })[LANG];
/** The made-up example in the chosen language, then the real runs as the models wrote them. */
const samples = DATA.samples
  .map((s) => (s === DATA.samples[0] && DATA.samples.find((x) => x.lang === LANG)) || s)
  .filter((s) => !s.lang || s.lang === LANG)
  .filter((s, i, all) => all.indexOf(s) === i);

/** Set the value the way a user would, so that React sees it. */
function type(el: HTMLInputElement | HTMLTextAreaElement, value: string) {
  const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement : HTMLInputElement;
  Object.getOwnPropertyDescriptor(proto.prototype, "value")!.set!.call(el, value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
}

const tab = (index: number) =>
  document.querySelectorAll<HTMLButtonElement>("[role=tablist] [role=tab]")[index];

function openSample(index: number) {
  const sample = samples[index]!;
  const form = document.querySelectorAll<HTMLFormElement>(".sources form")[1];
  if (!form) return;
  type(form.querySelector("input")!, sample.prompt);
  type(form.querySelector("textarea")!, sample.text);
  setTimeout(() => form.requestSubmit(), 50);
  tab(0)?.click();
}

function openGraph(index: number) {
  const graph = DATA.graphs[index]!;
  tab(3)?.click();
  setTimeout(() => {
    const input = document.querySelector<HTMLInputElement>("input[type=file]");
    if (!input) return;
    const files = new DataTransfer();
    files.items.add(new File([graph.text], graph.name, { type: "application/json" }));
    input.files = files.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }, 100);
}

function Demo() {
  const dialog = useRef<HTMLDialogElement>(null);
  const [shown, setShown] = useState({ title: "", text: "" });
  useEffect(() => {
    document.documentElement.lang = LANG;
    const timer = setTimeout(() => openSample(0), 200);
    const onClick = (e: MouseEvent) => {
      const link = (e.target as Element).closest?.("a[download]");
      const found = link && findExport(link.getAttribute("href")!);
      if (!found) return;
      e.preventDefault();
      setShown(found);
      dialog.current?.showModal();
    };
    document.addEventListener("click", onClick, true);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("click", onClick, true);
    };
  }, []);
  const row = { marginTop: 6, display: "flex", gap: 6, flexWrap: "wrap" } as const;
  return (
    <>
      <div style={{ background: "#fff7e0", borderBottom: "1px solid #e5c46b", padding: "8px 16px", fontSize: 14 }}>
        <strong>{text.title}</strong> {text.about}
        <details>
        <summary>{text.choose}</summary>
        <div style={row}>
          <span>{text.examples}</span>
          {samples.map((s, i) => (
            <button type="button" key={s.label} onClick={() => openSample(i)}>{labelOf(s)}</button>
          ))}
        </div>
        <div style={row}>
          <span>{text.graphs}</span>
          {DATA.graphs.map((g, i) => (
            <button type="button" key={g.label} onClick={() => openGraph(i)}>{labelOf(g)}</button>
          ))}
        </div>
        </details>
      </div>
      <App initialLang={LANG} />
      <dialog ref={dialog} style={{ width: "min(900px, 95vw)", maxHeight: "85vh" }}>
        <h3 style={{ marginTop: 0 }}>Export: {shown.title}</h3>
        <pre style={{ whiteSpace: "pre-wrap", maxHeight: "60vh", overflow: "auto" }}>{shown.text}</pre>
        <button type="button" onClick={() => dialog.current?.close()}>{text.close}</button>
      </dialog>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><Demo /></StrictMode>);
