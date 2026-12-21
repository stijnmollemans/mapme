import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import qwen from "../../tests/fixtures/internals/qwen3_capital.json?raw";
import { LabelsButton } from "./components/LabelsButton";
import type { InternalGraphView, InternalsModels } from "./types";

afterEach(() => vi.restoreAllMocks());

const VIEW: InternalGraphView = {
  id: "g1", target: { token: "x", position: 0, step_id: null }, unexplained: null, layers: [],
  disclaimer: "d", graph: JSON.parse(qwen),
};
const model = (id: string, labels: boolean) => ({
  id, hf_model: id, label: id, params_b: 1, license: "x", default: false, notes: [], model_url: "",
  weights_gb: 1, min_memory_gb: 2, labels_available: labels,
  transcoders: { ref: id, kind: "PLT", license: null, url: "" },
});

it("fetches labels only after consent and only for models with a mapping", async () => {
  const models: InternalsModels = { extra_installed: false, install_hint: "",
    models: [model("qwen3-0.6b", false), model("qwen3-4b", true)] };
  const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) =>
    String(input) === "/api/internals/models"
      ? new Response(JSON.stringify(models))
      : new Response(JSON.stringify({ ...VIEW, labelled: 7 })));
  const onGraph = vi.fn();
  const user = userEvent.setup();
  render(<LabelsButton view={VIEW} lang="en" onGraph={onGraph} onError={() => {}} />);
  await user.click(screen.getByRole("button", { name: "Fetch labels (Neuronpedia)" }));
  const select = await screen.findByRole("combobox");
  expect(select).toHaveValue("qwen3-4b");
  expect(screen.getAllByRole("option")).toHaveLength(1);
  const fetchButton = screen.getByRole("button", { name: "Fetch" });
  expect(fetchButton).toBeDisabled();
  expect(fetchMock).toHaveBeenCalledTimes(1);
  await user.click(screen.getByLabelText(/only the model, layer and feature number/));
  await user.click(fetchButton);
  const call = fetchMock.mock.calls[1];
  expect(call[0]).toBe("/api/internals/graphs/g1/labels");
  expect(JSON.parse((call[1] as RequestInit).body as string)).toEqual({ model_id: "qwen3-4b", consent: true });
  expect(await screen.findByRole("status")).toHaveTextContent("7 labels fetched");
  expect(onGraph).toHaveBeenCalled();
});
