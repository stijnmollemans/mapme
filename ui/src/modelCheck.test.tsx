import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ModelCheck } from "./components/ModelCheck";
import { describeSignal } from "./signals";
import { TRACE } from "./testTrace";
import type { Signal } from "./types";

afterEach(() => vi.restoreAllMocks());

const check = { model: "qwen3:4b", step: TRACE.nodes[1].id, kind: "logic", reason: "Bob is no admin.", date: "" };

function mockServer(reply: () => Response) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) =>
    String(input).startsWith("/api/models") ? new Response(JSON.stringify(["qwen3:4b"])) : reply());
}

it("contacts nothing until opened, then asks the chosen model", async () => {
  const after = { ...TRACE, check };
  const fetchMock = mockServer(() => new Response(
    `event: progress\ndata: {"parts":0}\n\nevent: trace\ndata: ${JSON.stringify(after)}\n\n`));
  const onTrace = vi.fn();
  render(<ModelCheck trace={TRACE} lang="en" onTrace={onTrace} onError={vi.fn()} />);
  expect(fetchMock).not.toHaveBeenCalled();
  await userEvent.click(screen.getByText("Have a model check it"));
  expect(await screen.findByDisplayValue("qwen3:4b")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Check" }));
  await vi.waitFor(() => expect(onTrace).toHaveBeenCalledWith(after));
  expect(fetchMock.mock.calls.at(-1)![0]).toBe("/api/traces/abc/check");
});

it("shows an error when the model gave no opinion", async () => {
  mockServer(() => new Response('event: error\ndata: {"message":"geen oordeel"}\n\n'));
  const onError = vi.fn();
  const onTrace = vi.fn();
  render(<ModelCheck trace={TRACE} lang="nl" onTrace={onTrace} onError={onError} />);
  await userEvent.click(screen.getByText("Laten nakijken door een model"));
  await screen.findByDisplayValue("qwen3:4b");
  await userEvent.click(screen.getByRole("button", { name: "Nakijken" }));
  await vi.waitFor(() => expect(onError).toHaveBeenCalledWith("geen oordeel"));
  expect(onTrace).not.toHaveBeenCalled();
});

it("shows the opinion, or that nothing was found", () => {
  const { rerender } = render(
    <ModelCheck trace={{ ...TRACE, check }} lang="fr" onTrace={vi.fn()} onError={vi.fn()} />);
  expect(screen.getByText(/étape 2: Bob is no admin\./)).toBeInTheDocument();
  rerender(<ModelCheck trace={{ ...TRACE, check: { ...check, step: null, reason: "" } }} lang="en"
    onTrace={vi.fn()} onError={vi.fn()} />);
  expect(screen.getByText(/That does not prove/)).toBeInTheDocument();
});

it("names the model in the signal", () => {
  const signal: Signal = { kind: "model_doubt", node_id: "n2", related: null, expression: null,
    expected: null, count: null, reason: "Bob is no admin.", model: "qwen3:4b" };
  expect(describeSignal(signal, TRACE, "en")).toBe("According to qwen3:4b this step is wrong: Bob is no admin.");
});
