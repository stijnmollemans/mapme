import { StrictMode, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import "../src/styles.css";
import { DATA, findExport } from "./shim";

/** Set the value the way a user would, so that React sees it. */
function type(el: HTMLInputElement | HTMLTextAreaElement, value: string) {
  const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement : HTMLInputElement;
  Object.getOwnPropertyDescriptor(proto.prototype, "value")!.set!.call(el, value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
}

const tab = (index: number) =>
  document.querySelectorAll<HTMLButtonElement>("[role=tablist] [role=tab]")[index];

function openSample(index: number) {
  const sample = DATA.samples[index]!;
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
        <strong>Demo van MapMe, stand {DATA.built}.</strong> Vooraf berekend door de echte kern; er draait
        hier geen model. Eigen tekst inlezen kan alleen in de lokale app.
        <details>
        <summary>Kies een ander voorbeeld</summary>
        <div style={row}>
          <span>Voorbeelden:</span>
          {DATA.samples.map((s, i) => (
            <button type="button" key={s.label} onClick={() => openSample(i)}>{s.label}</button>
          ))}
        </div>
        <div style={row}>
          <span>Attributiegrafen:</span>
          {DATA.graphs.map((g, i) => (
            <button type="button" key={g.label} onClick={() => openGraph(i)}>{g.label}</button>
          ))}
        </div>
        </details>
      </div>
      <App initialLang="nl" />
      <dialog ref={dialog} style={{ width: "min(900px, 95vw)", maxHeight: "85vh" }}>
        <h3 style={{ marginTop: 0 }}>Export: {shown.title}</h3>
        <pre style={{ whiteSpace: "pre-wrap", maxHeight: "60vh", overflow: "auto" }}>{shown.text}</pre>
        <button type="button" onClick={() => dialog.current?.close()}>Sluiten</button>
      </dialog>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><Demo /></StrictMode>);
