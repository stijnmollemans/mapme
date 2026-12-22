import { useRef, useState, type FormEvent } from "react";
import { importTrace, runModel, type RunParams } from "../api";
import { type Lang, translator } from "../i18n";
import type { TraceView } from "../types";

interface Props {
  lang: Lang;
  onTrace: (t: TraceView) => void;
  onError: (msg: string) => void;
}

export function ImportForm({ lang, onTrace, onError }: Props) {
  const t = translator(lang);
  const [text, setText] = useState("");
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      onTrace(await importTrace(text, prompt));
      setText(""); // don't keep the pasted raw reasoning on screen (spec N3)
    } catch (err) {
      onError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="panel">
      <h2>{t("import")}</h2>
      <label>
        {t("prompt")}
        <input value={prompt} onChange={(e) => setPrompt(e.target.value)} />
      </label>
      <label>
        {t("importHint")}
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={5} required />
      </label>
      <button type="submit" disabled={busy || !text.trim()}>{t("importButton")}</button>
    </form>
  );
}

/** "localhost:11434" means http://localhost:11434; a URL parser would read "localhost" as the scheme. */
function withScheme(address: string): string {
  const a = address.trim();
  return a === "" || a.includes("://") ? a : `http://${a}`;
}

/** Ollama forwards cloud models to its own servers, also from localhost (N1). */
const isCloud = (model: string) => /[:-]cloud$/i.test(model.trim());

export function RunForm({ lang, onTrace, onError }: Props) {
  const t = translator(lang);
  const [adapter, setAdapter] = useState<RunParams["adapter"]>("ollama");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("qwen3:8b");
  const [think, setThink] = useState<string>("true");
  const [prompt, setPrompt] = useState("");
  const [allowRemote, setAllowRemote] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [received, setReceived] = useState<number | null>(null);
  const [answer, setAnswer] = useState("");
  const [runs, setRuns] = useState(1);
  const [run, setRun] = useState(1);
  const abort = useRef<AbortController | null>(null);

  const server = withScheme(baseUrl);
  const isRemote = (adapter === "ollama" && isCloud(model)) || (() => {
    try {
      return server !== "" && !["localhost", "127.0.0.1", "[::1]"].includes(new URL(server).hostname);
    } catch {
      return false;
    }
  })();

  async function submit(e: FormEvent) {
    e.preventDefault();
    const controller = new AbortController();
    abort.current = controller;
    const params: RunParams = {
      adapter, model, prompt,
      base_url: server || undefined,
      think: think === "true" ? true : think === "false" ? false : (think as RunParams["think"]),
      allow_remote: allowRemote,
      api_key: apiKey || undefined,
    };
    try {
      let failed = false;
      for (let i = 1; i <= runs && !failed && !controller.signal.aborted; i += 1) {
        setRun(i);
        setReceived(0);
        setAnswer("");
        await runModel(params, (ev) => {
          // Reasoning is counted, not shown (spec N3); the answer streams in.
          if (ev.event === "thinking") setReceived((n) => (n ?? 0) + ev.data.text.length);
          else if (ev.event === "answer") setAnswer((a) => a + ev.data.text);
          else if (ev.event === "trace") onTrace(ev.data);
          else if (ev.event === "error") {
            failed = true;
            onError(ev.data.message);
          }
        }, controller.signal);
      }
    } catch (err) {
      if (!controller.signal.aborted) onError((err as Error).message);
    } finally {
      setReceived(null);
    }
  }

  return (
    <form onSubmit={submit} className="panel">
      <h2>{t("run")}</h2>
      <label>
        {t("adapter")}
        <select value={adapter} onChange={(e) => setAdapter(e.target.value as RunParams["adapter"])}>
          <option value="ollama">Ollama</option>
          <option value="openai">OpenAI-compatible (vLLM, llama.cpp, LM Studio)</option>
        </select>
      </label>
      <label>
        {t("server")}
        <input value={baseUrl} onChange={(e) => {
          setBaseUrl(e.target.value);
          setAllowRemote(false); // consent is per server (N1)
        }} placeholder={
          adapter === "ollama" ? "http://localhost:11434" : "http://localhost:8000/v1"} />
      </label>
      {isRemote && (
        <div className="warning" role="alert">
          <p>{t("remoteWarning")}</p>
          <label className="inline">
            <input type="checkbox" checked={allowRemote}
              onChange={(e) => setAllowRemote(e.target.checked)} />
            {t("remoteConsent")}
          </label>
        </div>
      )}
      {adapter === "openai" && (
        <label>
          {t("apiKey")}
          <input type="password" autoComplete="off" value={apiKey}
            onChange={(e) => setApiKey(e.target.value)} />
        </label>
      )}
      <label>
        {t("model")}
        <input value={model} required onChange={(e) => {
          setModel(e.target.value);
          if (isCloud(e.target.value)) setAllowRemote(false); // consent is per cloud model (N1)
        }} />
      </label>
      {adapter === "ollama" && (
        <label>
          {t("thinking")}
          <select value={think} onChange={(e) => setThink(e.target.value)}>
            <option value="true">on</option>
            <option value="false">off</option>
            <option value="low">low</option>
            <option value="medium">medium</option>
            <option value="high">high</option>
          </select>
        </label>
      )}
      <label>
        {t("prompt")}
        <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={3} required />
      </label>
      <label>
        {t("runs")}
        <select value={runs} onChange={(e) => setRuns(Number(e.target.value))}>
          {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
      </label>
      <button type="submit" disabled={received !== null || (isRemote && !allowRemote)}>
        {t("runButton")}
      </button>
      {received !== null && (
        <button type="button" onClick={() => abort.current?.abort()}>{t("stopButton")}</button>
      )}
      {received !== null && (
        <p role="status">{runs > 1 && `${run}/${runs} · `}{t("streaming")} {received} {t("chars")}</p>
      )}
      {received !== null && answer && <p className="answer-live">{answer}</p>}
    </form>
  );
}
