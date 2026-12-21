import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import qwen from "../../tests/fixtures/internals/qwen3_capital.json?raw";
import App from "./App";
import type { InternalsModels } from "./types";

vi.mock("cytoscape", () => {
  const fake = (): unknown => new Proxy(() => {}, {
    get: (_t, key) => (key === "empty" ? () => true : fake),
    apply: () => fake(),
  });
  return { default: () => fake() };
});

afterEach(() => vi.restoreAllMocks());

const MODELS: InternalsModels = {
  extra_installed: true,
  install_hint: 'pip install "mapme[internals]"',
  models: [{
    id: "qwen3-0.6b", hf_model: "Qwen/Qwen3-0.6B", label: "Qwen3 0.6B", params_b: 0.6,
    license: "Apache-2.0", default: true, notes: [], model_url: "https://huggingface.co/Qwen/Qwen3-0.6B",
    weights_gb: 1.2, min_memory_gb: 5,
    transcoders: { ref: "mwhanna/qwen3-0.6b-transcoders-lowl0", kind: "PLT", license: "MIT",
                   url: "https://huggingface.co/mwhanna/qwen3-0.6b-transcoders-lowl0" },
  }],
};

const sse = (...events: [string, unknown][]) =>
  events.map(([e, d]) => `event: ${e}\ndata: ${JSON.stringify(d)}\n\n`).join("");

function mockFetch(runBody: string, models = MODELS) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = String(input);
    if (url === "/api/internals/models") return new Response(JSON.stringify(models));
    if (url === "/api/internals/run") return new Response(runBody, { status: 200 });
    return new Response("{}", { status: 404 });
  });
}

it("needs consent before computing, then shows the computed graph", async () => {
  const graph = JSON.parse(qwen);
  const view = { id: "g9", target: { token: " Brussel", position: 5, step_id: null },
                 unexplained: 0.1, layers: [], disclaimer: "Replacement", graph };
  const fetchMock = mockFetch(sse(["stage", { stage: "check" }], ["stage", { stage: "load" }],
    ["graph", view]));
  const first = { ...view, id: "g1" };
  const user = userEvent.setup();
  render(<App initialLang="en" />);
  // reach the Internal tab by loading a graph first (no trace needed)
  fetchMock.mockImplementationOnce(async () => new Response(JSON.stringify(first)));
  await user.upload(screen.getByLabelText(/Load attribution graph/),
    new File([qwen], "q.json", { type: "application/json" }));

  const form = await screen.findByRole("form", { name: "Compute graph (locally)" });
  const button = within(form).getByRole("button", { name: "Compute" });
  await user.type(within(form).getByLabelText("Text to analyse"), "The capital of Belgium is");
  expect(button).toBeDisabled();
  expect(form).toHaveTextContent("Qwen/Qwen3-0.6B");
  expect(form).toHaveTextContent("licence MIT");
  await user.click(within(form).getByLabelText(/I agree to this download/));
  await user.click(button);

  const call = fetchMock.mock.calls.find((c) => c[0] === "/api/internals/run")!;
  expect(JSON.parse((call[1] as RequestInit).body as string)).toEqual({
    model_id: "qwen3-0.6b", prompt: "The capital of Belgium is", confirm_download: true,
  });
  expect(await screen.findByRole("link", { name: "GraphML" })).toHaveAttribute(
    "href", "/api/internals/graphs/g9/export?format=graphml");
});

it("explains how to install the extension when it is missing", async () => {
  const fetchMock = mockFetch("", { ...MODELS, extra_installed: false });
  const user = userEvent.setup();
  render(<App initialLang="en" />);
  const graph = JSON.parse(qwen);
  fetchMock.mockImplementationOnce(async () => new Response(JSON.stringify({
    id: "g1", target: { token: "x", position: 0, step_id: null }, unexplained: null, layers: [],
    disclaimer: "d", graph })));
  await user.upload(screen.getByLabelText(/Load attribution graph/),
    new File([qwen], "q.json", { type: "application/json" }));
  const form = await screen.findByRole("form", { name: "Compute graph (locally)" });
  expect(form).toHaveTextContent('pip install "mapme[internals]"');
  expect(within(form).getByRole("button", { name: "Compute" })).toBeDisabled();
});
