import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { sameQuestion } from "./compare";
import { RunsPanel } from "./components/RunsPanel";
import { TRACE } from "./testTrace";

afterEach(() => vi.restoreAllMocks());
const RUNS = ["a", "b", "c"].map((id) => ({ ...TRACE, id }));

it("only groups the same question and model", () => {
  const other = { ...TRACE, id: "d", prompt: "Something else" };
  const model = { ...TRACE, id: "e", meta: { ...TRACE.meta, model: "gpt-oss" } };
  expect(sameQuestion([...RUNS, other, model], RUNS[0]!).map((r) => r.id)).toEqual(["a", "b", "c"]);
  const blank = { ...TRACE, prompt: " " };
  expect(sameQuestion([blank, { ...blank, id: "f" }], blank)).toEqual([]);
});

it("shows how many runs agree and opens the odd one out", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify({
    groups: [{ outcome: "42", trace_ids: ["a", "c"] }, { outcome: "41", trace_ids: ["b"] }], unclear: [] })));
  const onTrace = vi.fn();
  render(<RunsPanel trace={RUNS[0]!} history={RUNS} lang="nl" onTrace={onTrace} />);
  expect(await screen.findByText(/niet eens/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "run 2" }));
  expect(onTrace).toHaveBeenCalledWith(RUNS[1]);
});

it("stays away for a single run", () => {
  const fetchMock = vi.spyOn(globalThis, "fetch");
  const { container } = render(
    <RunsPanel trace={RUNS[0]!} history={[RUNS[0]!]} lang="nl" onTrace={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
  expect(fetchMock).not.toHaveBeenCalled();
});
