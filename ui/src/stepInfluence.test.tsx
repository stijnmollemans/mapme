import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DetailPanel } from "./components/DetailPanel";
import { compareInfluence, influentialSteps, PROMPT_STEP } from "./internals";
import { TRACE } from "./testTrace";
import type { InternalsModels, TraceView } from "./types";

afterEach(() => vi.restoreAllMocks());

const [a, b, c] = TRACE.nodes.map((n) => n.id);
const WITH: TraceView = {
  ...TRACE,
  edges: [{ source: c, target: b, type: "follows_from" }],
  internals: { graphs: [], step_influence: {
    [c]: [{ step: a, share: 0.6 }, { step: PROMPT_STEP, share: 0.38 }, { step: b, share: 0.02 }],
  } },
};

it("compares internal shares with textual relations (G6)", () => {
  const rows = compareInfluence(WITH, c, WITH.internals!.step_influence[c]);
  expect(rows.map((r) => r.step)).toEqual([PROMPT_STEP, a, b]);
  expect(rows.find((r) => r.step === b)!.flag).toBe("text_without_internal");
  expect(rows.find((r) => r.step === a)!.flag).toBe("internal_without_text");
  expect(influentialSteps(WITH, c)).toEqual([a]);
  expect(influentialSteps(TRACE, c)).toEqual([]);
});

it("shows the influence table with flags for a computed step", () => {
  render(<DetailPanel trace={WITH} lang="en" nodeId={c} onSelect={() => {}} onTrace={() => {}}
    onError={() => {}} />);
  const section = screen.getByRole("region", { name: "Internal influence" });
  const rows = within(section).getAllByRole("row");
  expect(rows).toHaveLength(4);
  expect(rows[2]).toHaveTextContent("60%");
  expect(rows[2]).toHaveTextContent("strong internally, not in the text");
  expect(rows[3]).toHaveTextContent("text without internal support");
});

it("computes the influence only after consent and updates the trace", async () => {
  const models: InternalsModels = { extra_installed: true, install_hint: "", models: [{
    id: "qwen3-0.6b", hf_model: "Qwen/Qwen3-0.6B", label: "Qwen3 0.6B", params_b: 0.6,
    license: "Apache-2.0", default: true, notes: [], model_url: "", weights_gb: 1.2,
    min_memory_gb: 5, transcoders: { ref: "x/y", kind: "PLT", license: null, url: "" } }] };
  const sse = `event: stage\ndata: {"stage":"attribute"}\n\nevent: influence\ndata: ${JSON.stringify(
    { trace: WITH, node_id: c, graph_id: "t:0" })}\n\n`;
  const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) =>
    String(input) === "/api/internals/models"
      ? new Response(JSON.stringify(models)) : new Response(sse));
  const onTrace = vi.fn();
  const user = userEvent.setup();
  render(<DetailPanel trace={TRACE} lang="en" nodeId={c} onSelect={() => {}} onTrace={onTrace}
    onError={() => {}} />);
  await user.click(screen.getByRole("button", { name: "Compute internal influence" }));
  const compute = await screen.findByRole("button", { name: "Compute" });
  expect(compute).toBeDisabled();
  await user.click(screen.getByLabelText(/I agree to the download/));
  await user.click(compute);
  const call = fetchMock.mock.calls.find((x) => x[0] === "/api/internals/step-influence")!;
  expect(JSON.parse((call[1] as RequestInit).body as string)).toEqual({
    trace_id: TRACE.id, node_id: c, model_id: "qwen3-0.6b", confirm_download: true });
  expect(onTrace).toHaveBeenCalledWith(WITH);
});
