import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import { compareTraces, remember, traceLabel, traceStats } from "./compare";
import { TRACE } from "./testTrace";
import type { TraceView } from "./types";

vi.mock("./components/GraphView", () => ({
  GraphView: () => <div data-testid="graph" />,
}));

afterEach(() => vi.restoreAllMocks());

const OTHER: TraceView = {
  ...TRACE,
  id: "def",
  meta: { ...TRACE.meta, model: "deepseek-r1:8b" },
  answer: "41",
  nodes: [
    { ...TRACE.nodes[0], id: "m1" },
    { ...TRACE.nodes[0], id: "m2", type: "check", summary: "Check 17+20" },
    { ...TRACE.nodes[0], id: "m3", type: "check", summary: "Check again" },
    { ...TRACE.nodes[2], id: "m4", summary: "The answer is 41" },
  ],
  edges: [],
};

describe("compare", () => {
  it("counts steps per type", () => {
    const s = traceStats(OTHER);
    expect(s.steps).toBe(4);
    expect(s.byType.check).toBe(2);
    expect(s.hasConclusion).toBe(true);
  });

  it("lists only types present in either trace", () => {
    const c = compareTraces(TRACE, OTHER);
    expect(c.samePrompt).toBe(true);
    expect(c.rows.map((r) => r.type)).toEqual(["rephrase", "check", "correction", "conclusion"]);
    expect(c.rows.find((r) => r.type === "check")).toEqual({ type: "check", left: 0, right: 2 });
  });

  it("flags different prompts, ignoring case and spacing", () => {
    expect(compareTraces(TRACE, { ...OTHER, prompt: " 17+25? " }).samePrompt).toBe(true);
    expect(compareTraces(TRACE, { ...OTHER, prompt: "18+25?" }).samePrompt).toBe(false);
  });

  it("keeps a bounded history and replaces updated traces", () => {
    let h = remember([], TRACE);
    h = remember(h, OTHER);
    h = remember(h, { ...TRACE, answer: "updated" });
    expect(h.map((t) => t.id)).toEqual(["abc", "def"]);
    expect(h[0].answer).toBe("updated");
    expect(remember(h, { ...TRACE, id: "x" }, 2).map((t) => t.id)).toEqual(["def", "x"]);
    expect(traceLabel(OTHER, 1)).toBe("#2 deepseek-r1:8b · 17+25? (4)");
  });
});

it("compares two imported traces side by side", async () => {
  const fetchMock = vi.spyOn(globalThis, "fetch");
  fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(TRACE), { status: 200 }));
  fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(OTHER), { status: 200 }));
  const user = userEvent.setup();
  render(<App initialLang="en" />);

  await user.type(screen.getByLabelText(/Paste model output/), "<think>a</think>42");
  await user.click(screen.getByRole("button", { name: "Read" }));
  expect(await screen.findByRole("tab", { name: "Compare" })).toBeDisabled();

  await user.click(screen.getByRole("button", { name: "New analysis" }));
  await user.type(screen.getByLabelText(/Paste model output/), "<think>b</think>41");
  await user.click(screen.getByRole("button", { name: "Read" }));
  const tab = screen.getByRole("tab", { name: "Compare" });
  await vi.waitFor(() => expect(tab).toBeEnabled());
  await user.click(tab);

  const table = screen.getByRole("table", { name: "Steps per type" });
  const check = within(table).getByRole("row", { name: /Check/ });
  expect(check).toHaveTextContent("Check02");
  expect(within(table).getByRole("row", { name: /steps/ })).toHaveTextContent("34");
  expect(screen.getByRole("region", { name: "Trace A" })).toHaveTextContent("The answer is 42");
  expect(screen.getByRole("region", { name: "Trace B" })).toHaveTextContent("The answer is 41");
  expect(screen.queryByText(/different questions/)).not.toBeInTheDocument();

  await user.selectOptions(screen.getByRole("combobox", { name: "Trace B" }), "abc");
  expect(screen.getByText(/comparing a trace with itself/)).toBeInTheDocument();
});
