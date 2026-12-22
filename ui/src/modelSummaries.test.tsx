import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ModelSummaries } from "./components/ModelSummaries";
import { TRACE } from "./testTrace";

afterEach(() => vi.restoreAllMocks());

function mockServer(reply: () => Response) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) =>
    String(input).startsWith("/api/models") ? new Response(JSON.stringify(["qwen3:8b"])) : reply());
}

it("contacts nothing until opened, then rewrites with the chosen model", async () => {
  const after = { ...TRACE, nodes: TRACE.nodes.map((n) => ({ ...n, summary_source: "model" as const })) };
  const fetchMock = mockServer(() => new Response(
    `event: progress\ndata: {"done":0,"total":3}\n\nevent: trace\ndata: ${JSON.stringify(after)}\n\n`));
  const onTrace = vi.fn();
  const onError = vi.fn();
  render(<ModelSummaries trace={TRACE} lang="nl" onTrace={onTrace} onError={onError} />);
  expect(fetchMock).not.toHaveBeenCalled();
  await userEvent.click(screen.getByText(/^Samenvattingen/));
  expect(await screen.findByDisplayValue("qwen3:8b")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Herschrijven met model" }));
  await vi.waitFor(() => expect(onTrace).toHaveBeenCalledWith(after));
  const [url, init] = fetchMock.mock.calls.at(-1)!;
  expect(url).toBe("/api/traces/abc/summaries");
  expect(init?.body).toBe('{"model":"qwen3:8b"}');
  expect(onError).not.toHaveBeenCalled();
});

it("shows why the server refused", async () => {
  mockServer(() => new Response(JSON.stringify({ detail: "Ollama is niet bereikbaar" }), { status: 502 }));
  const onError = vi.fn();
  render(<ModelSummaries trace={TRACE} lang="en" onTrace={vi.fn()} onError={onError} />);
  await userEvent.click(screen.getByText(/^Summaries/));
  await userEvent.click(await screen.findByRole("button", { name: "Restore default" }));
  await vi.waitFor(() => expect(onError).toHaveBeenCalledWith("Ollama is niet bereikbaar"));
});
