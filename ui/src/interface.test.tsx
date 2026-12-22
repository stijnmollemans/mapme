import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import { DetailPanel } from "./components/DetailPanel";
import { Legend } from "./components/Legend";
import { RunForm } from "./components/Sources";
import { inLanguage } from "./i18n";
import { SAMPLE } from "./sample";
import { TRACE } from "./testTrace";

vi.mock("./components/GraphView", () => ({ GraphView: () => <div data-testid="graph" /> }));
afterEach(() => vi.restoreAllMocks());

const noop = () => {};
const mockTrace = () => vi.spyOn(globalThis, "fetch").mockImplementation(
  async () => new Response(JSON.stringify(TRACE)));

it("opens the example, folds the input away and brings it back", async () => {
  const fetchMock = mockTrace();
  const user = userEvent.setup();
  render(<App initialLang="en" />);
  expect(screen.queryByRole("button", { name: "New analysis" })).toBeNull();
  await user.click(screen.getByRole("button", { name: "View an example" }));

  const title = await screen.findByRole("heading", { name: "17+25?" });
  expect(JSON.parse(String(fetchMock.mock.calls[0]![1]!.body))).toMatchObject({ text: SAMPLE.en.text });
  await waitFor(() => expect(title).toHaveFocus());
  expect(screen.queryByRole("button", { name: "Start" })).toBeNull();

  await user.click(screen.getByRole("button", { name: "New analysis" }));
  expect(screen.getByRole("button", { name: "Start" })).toBeVisible();
  expect(screen.getAllByRole("textbox")[0]).toHaveFocus();
});

it("closes the export menu with Escape and returns the focus", async () => {
  mockTrace();
  const user = userEvent.setup();
  render(<App initialLang="en" />);
  await user.click(screen.getByRole("button", { name: "View an example" }));
  const button = await screen.findByRole("button", { name: "Export" });
  await user.click(button);
  expect(screen.getAllByRole("link")).toHaveLength(6);
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("link")).toBeNull();
  expect(button).toHaveFocus();
});

it("explains the step types and filters on one", async () => {
  const onType = vi.fn();
  const { rerender } = render(<Legend trace={TRACE} lang="nl" type="" onType={onType} />);
  expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(
    ["Herformulering 1", "Correctie 1", "Conclusie 1"]);
  await userEvent.click(screen.getByRole("button", { name: "Correctie 1" }));
  expect(onType).toHaveBeenLastCalledWith("correction");
  rerender(<Legend trace={TRACE} lang="nl" type="correction" onType={onType} />);
  await userEvent.click(screen.getByRole("button", { name: "Correctie 1", pressed: true }));
  expect(onType).toHaveBeenLastCalledWith("");
});

it("steps through the reasoning with previous and next", async () => {
  const onSelect = vi.fn();
  render(<DetailPanel trace={TRACE} lang="nl" nodeId="n1" onSelect={onSelect} onTrace={noop} onError={noop} />);
  expect(screen.getByRole("button", { name: "Vorige stap" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Volgende stap" }));
  expect(onSelect).toHaveBeenCalledWith("n2");
});

it("keeps the external server warning outside the folded options (N1)", async () => {
  render(<RunForm lang="nl" onTrace={noop} onError={noop} />);
  await userEvent.type(screen.getByLabelText(/Server-URL/), "https://gpu.example.com");
  expect(screen.getByRole("alert").closest("details")).toBeNull();
});

it("stays open until the last run is done", async () => {
  const sse = `event: trace\ndata: ${JSON.stringify(TRACE)}\n\n`;
  let finish = noop;
  const held = new Promise<void>((ok) => { finish = ok; });
  let calls = 0;
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
    calls += 1;
    if (calls === 2) await held;
    return new Response(sse);
  });
  const onTrace = vi.fn();
  const onDone = vi.fn();
  const user = userEvent.setup();
  render(<RunForm lang="nl" onTrace={onTrace} onError={noop} onDone={onDone} />);
  await user.type(screen.getByLabelText("Vraag"), "17+25?");
  await user.selectOptions(screen.getByLabelText("Aantal keer"), "2");
  await user.click(screen.getByRole("button", { name: "Start" }));
  await waitFor(() => expect(calls).toBe(2));
  expect(onTrace).toHaveBeenCalledTimes(1);
  expect(onDone).not.toHaveBeenCalled();
  finish();
  await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1));
});

it("shows the disclaimer in the chosen language and leaves other text alone", () => {
  expect(inLanguage("Geen bewijs. / No proof.", "nl")).toBe("Geen bewijs.");
  expect(inLanguage("Geen bewijs. / No proof.", "en")).toBe("No proof.");
  expect(inLanguage("Disclaimer text", "en")).toBe("Disclaimer text");
});

it("dismisses an error message", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ detail: "kapot" }), { status: 422 }));
  render(<App initialLang="nl" />);
  await userEvent.click(screen.getByRole("button", { name: "Voorbeeld bekijken" }));
  const alert = await screen.findByRole("alert");
  expect(within(alert).getByText(/kapot/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Melding sluiten" }));
  expect(screen.queryByRole("alert")).toBeNull();
});

it("offers the session as test results, and training data only after a choice", async () => {
  const item = { id: "abc", model: "m", prompt: "17+25?", steps: 3, created: "2026-12-22T05:00:00Z" };
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify([item])));
  render(<App initialLang="en" />);
  await userEvent.click(screen.getByRole("button", { name: "Earlier traces" }));
  expect(await screen.findByRole("link", { name: "Download test results" })).toHaveAttribute("href", "/api/dataset");
  await userEvent.click(screen.getByRole("checkbox", { name: /training files/ }));
  expect(screen.getByRole("alert")).toHaveTextContent("raw reasoning");
  expect(screen.getByRole("link", { name: /training data/ })).toHaveAttribute("href", "/api/dataset?include_raw=true");
});
