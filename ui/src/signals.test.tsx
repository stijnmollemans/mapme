import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import { SignalsPanel } from "./components/SignalsPanel";
import { toElements } from "./graph";
import { matchingSteps, NO_FILTER } from "./signals";
import { TRACE } from "./testTrace";
import type { Signal, TraceView } from "./types";

vi.mock("./components/GraphView", () => ({ GraphView: () => <div data-testid="graph" /> }));
afterEach(() => vi.restoreAllMocks());

const signal = (s: Partial<Signal>): Signal => ({
  kind: "arithmetic", node_id: "n1", related: null, expression: null, expected: null, count: null, ...s,
});
const FLAGGED: TraceView = {
  ...TRACE,
  signals: [
    signal({ expression: "17 + 25 = 41", expected: "42" }),
    signal({ kind: "revised", node_id: "n2", related: "n3", expected: "41" }),
  ],
};

it("lists signals in both languages and jumps to the step", async () => {
  const onSelect = vi.fn();
  const { rerender } = render(<SignalsPanel trace={FLAGGED} lang="nl" onSelect={onSelect} />);
  expect(screen.getByText(/17 \+ 25 = 41 \(verwacht 42\)/)).toBeInTheDocument();
  expect(screen.getByText(/later herzien in stap 3/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Stap 2" }));
  expect(onSelect).toHaveBeenCalledWith("n2");
  rerender(<SignalsPanel trace={{ ...FLAGGED, signals_complete: false }} lang="en" onSelect={onSelect} />);
  expect(screen.getByText(/Only the summaries were checked/)).toBeInTheDocument();
});

it("points to the answer when the signal is not about a step", async () => {
  const onSelect = vi.fn();
  const trace = { ...TRACE, signals: [signal({ node_id: null, expression: "7,50 + 0,45 = 8,00", expected: "7,95" })] };
  render(<><SignalsPanel trace={trace} lang="nl" onSelect={onSelect} /><section id="answer" tabIndex={-1} /></>);
  await userEvent.click(screen.getByRole("button", { name: "Antwoord" }));
  expect(document.getElementById("answer")).toHaveFocus();
  expect(onSelect).not.toHaveBeenCalled();
  expect(matchingSteps(trace, { ...NO_FILTER, only: "signals" })?.size).toBe(0);
});

it("marks flagged steps in the graph with text, not only colour", () => {
  const labels = toElements(FLAGGED, "nl").slice(0, 3).map((e) => String(e.data.label));
  expect(labels.map((l) => l.includes("⚠"))).toEqual([true, true, false]);
});

it("filters on words, type, signals and notes", () => {
  const trace: TraceView = { ...FLAGGED, nodes: FLAGGED.nodes.map((n) =>
    n.id === "n3" ? { ...n, annotations: [{ text: "Één controle", label: null }] } : n) };
  const ids = (f: Partial<typeof NO_FILTER>) => {
    const m = matchingSteps(trace, { ...NO_FILTER, ...f });
    return m && [...m];
  };
  expect(ids({})).toBeNull();
  expect(ids({ text: "WANTS 17" })).toEqual(["n1"]);
  expect(ids({ text: "een" })).toEqual(["n3"]);
  expect(ids({ type: "correction" })).toEqual(["n2"]);
  expect(ids({ only: "signals" })).toEqual(["n1", "n2"]);
  expect(ids({ only: "notes" })).toEqual(["n3"]);
  expect(ids({ text: "nothing" })).toEqual([]);
});

it("reopens and erases earlier traces", async () => {
  const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (init?.method === "DELETE") return new Response(JSON.stringify({ deleted: "abc" }));
    if (url === "/api/traces")
      return new Response(JSON.stringify([
        { id: "abc", model: "qwen3:8b", prompt: "17+25?", steps: 3, created: "2026-12-20T00:00:00Z" }]));
    if (url === "/api/traces/abc") return new Response(JSON.stringify(TRACE));
    throw new Error(`unexpected ${url}`);
  });
  const user = userEvent.setup();
  render(<App initialLang="en" />);
  expect(fetchMock).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "Earlier traces" }));
  await user.click(await screen.findByRole("button", { name: "17+25?" }));
  expect(await screen.findByTestId("graph")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Earlier traces" }));
  await user.click(await screen.findByRole("button", { name: "Erase: 17+25?" }));
  expect(await screen.findByText("No traces in this session yet.")).toBeInTheDocument();
  expect(screen.queryByTestId("graph")).not.toBeInTheDocument();
});
