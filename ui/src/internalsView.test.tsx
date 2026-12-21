import qwen from "../../tests/fixtures/internals/qwen3_capital.json?raw";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import type { InternalGraphView } from "./types";

vi.mock("cytoscape", () => {
  // Any chain of calls on the fake graph works and returns another fake.
  const fake = (): unknown => new Proxy(() => {}, {
    get: (_t, key) => (key === "empty" ? () => true : fake),
    apply: () => fake(),
  });
  return { default: () => fake() };
});

afterEach(() => vi.restoreAllMocks());

const graph = JSON.parse(qwen);
const VIEW: InternalGraphView = {
  id: "g1", target: { token: " Brussel", position: 5, step_id: null }, unexplained: 0.18,
  layers: ["E", "0", "1", "2", "3", "4", "5", "7"], disclaimer: "Replacement model disclaimer", graph,
};

it("imports a graph without a trace and offers a table alternative", async () => {
  const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify(VIEW), { status: 200 }),
  );
  const user = userEvent.setup();
  render(<App initialLang="en" />);

  const file = new File([JSON.stringify(graph)], "qwen.json", { type: "application/json" });
  await user.upload(screen.getByLabelText(/Load attribution graph/), file);

  expect(await screen.findByRole("tab", { name: "Internal", selected: true })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: "Graph" })).toBeDisabled();
  const sent = JSON.parse((fetchMock.mock.calls[0][1] as RequestInit).body as string);
  expect(sent).toMatchObject({ filename: "qwen.json", trace_id: null });
  expect(screen.getByRole("note")).toHaveTextContent("Replacement model disclaimer");
  expect(screen.getByRole("note")).toHaveTextContent("18%");
  expect(screen.getByText(/Target/)).toHaveTextContent('" Brussel"');

  expect(screen.getByRole("link", { name: "GraphML" })).toHaveAttribute(
    "href", "/api/internals/graphs/g1/export?format=graphml");

  await user.click(screen.getByLabelText("As table"));
  const table = screen.getByRole("table", { name: "Internal" });
  const rows = within(table).getAllByRole("row");
  expect(rows.length).toBeGreaterThan(1);
  await user.click(within(rows[1]).getAllByRole("button")[1]);
  expect(screen.getByRole("complementary")).toHaveTextContent("Strongest influence from");
});

it("shows the server's refusal of a pickle file", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ detail: ".pt-bestanden worden geweigerd" }), { status: 422 }),
  );
  const user = userEvent.setup({ applyAccept: false });
  render(<App initialLang="en" />);
  await user.upload(screen.getByLabelText(/Load attribution graph/),
    new File(["\x80\x04"], "graph.pt"));
  expect(await screen.findByRole("alert")).toHaveTextContent("geweigerd");
});
