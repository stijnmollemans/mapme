import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import { TRACE } from "./testTrace";

vi.mock("./components/GraphView", () => ({
  GraphView: () => <div data-testid="graph" />,
}));

afterEach(() => vi.restoreAllMocks());

it("imports a trace, shows summaries and navigates the list with the keyboard", async () => {
  const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify(TRACE), { status: 200 }),
  );
  const user = userEvent.setup();
  render(<App initialLang="en" />);

  await user.type(screen.getByLabelText(/Paste model output/), "<think>x</think>42");
  await user.click(screen.getByRole("button", { name: "Read" }));

  expect(await screen.findByTestId("graph")).toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledWith("/api/import", expect.objectContaining({ method: "POST" }));
  expect(screen.getByRole("note")).toHaveTextContent("Disclaimer text");
  expect(screen.getByText(/Raw reasoning text is not shown/)).toBeInTheDocument();

  await user.click(screen.getByRole("tab", { name: "List" }));
  const list = screen.getByRole("listbox", { name: "List" });
  expect(within(list).getAllByRole("option")).toHaveLength(3);
  expect(within(list).getAllByRole("option")[0]).toHaveAttribute("aria-selected", "true");

  list.focus();
  await user.keyboard("{ArrowDown}");
  expect(within(list).getAllByRole("option")[1]).toHaveAttribute("aria-selected", "true");
  const details = screen.getByRole("complementary");
  expect(details).toHaveTextContent("Correction");
  expect(details).toHaveTextContent("corrects");

  await user.click(within(details).getByRole("button", { name: "#1" }));
  expect(within(list).getAllByRole("option")[0]).toHaveAttribute("aria-selected", "true");

  await user.click(screen.getByRole("button", { name: "Export" }));
  expect(screen.getByRole("link", { name: "GraphML" })).toHaveAttribute(
    "href", "/api/traces/abc/export?format=graphml",
  );
});

it("blocks a remote server until the user consents", async () => {
  const user = userEvent.setup();
  render(<App initialLang="en" />);
  await user.type(screen.getByLabelText(/Server URL/), "https://gpu.example.com");
  expect(screen.getByRole("alert")).toHaveTextContent("leave your computer");
  const start = screen.getByRole("button", { name: "Start" });
  expect(start).toBeDisabled();
  await user.click(screen.getByLabelText(/I agree/));
  await user.type(screen.getByLabelText(/^Question/, { selector: "textarea" }), "q");
  expect(start).toBeEnabled();
});

it("shows errors from the server", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ detail: "no Harmony analysis/final messages found" }), { status: 422 }),
  );
  const user = userEvent.setup();
  render(<App initialLang="en" />);
  await user.type(screen.getByLabelText(/Paste model output/), "bad");
  await user.click(screen.getByRole("button", { name: "Read" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("no Harmony");
});

it("annotates a step, corrects its type and shows raw text only after confirming", async () => {
  const annotated = {
    ...TRACE,
    nodes: TRACE.nodes.map((n, i) =>
      i === 0 ? { ...n, type: "assumption" as const, annotations: [{ text: "key", label: "crucial" as const }] } : n),
  };
  const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (url === "/api/import") return new Response(JSON.stringify(TRACE));
    if (url.endsWith("/raw?confirm=true")) return new Response(JSON.stringify({ text: "RAW STEP TEXT" }));
    if (init?.method === "PATCH") return new Response(JSON.stringify(annotated));
    throw new Error(`unexpected ${url}`);
  });
  const user = userEvent.setup();
  render(<App initialLang="en" />);
  await user.type(screen.getByLabelText(/Paste model output/), "<think>x</think>42");
  await user.click(screen.getByRole("button", { name: "Read" }));
  await screen.findByTestId("graph");

  const details = screen.getByRole("complementary");
  await user.type(within(details).getByLabelText("Note"), "key");
  await user.selectOptions(within(details).getByLabelText("Label"), "crucial");
  await user.click(within(details).getByRole("button", { name: "Add note" }));
  const patch = fetchMock.mock.calls.find(([, init]) => init?.method === "PATCH")!;
  expect(JSON.parse(String(patch[1]!.body))).toEqual({ annotations: [{ text: "key", label: "crucial" }] });
  expect(await within(details).findByText("crucial", { selector: ".tag" })).toBeInTheDocument();

  await user.selectOptions(within(details).getByLabelText("Correct type"), "assumption");
  const typePatch = fetchMock.mock.calls.filter(([, init]) => init?.method === "PATCH").at(-1)!;
  expect(JSON.parse(String(typePatch[1]!.body))).toEqual({ type: "assumption" });

  // Raw text: hidden, then a warning, then shown only after confirming.
  expect(screen.queryByText("RAW STEP TEXT")).not.toBeInTheDocument();
  await user.click(within(details).getByRole("button", { name: "Show raw text" }));
  expect(within(details).getByRole("alertdialog")).toHaveTextContent("harmful content");
  expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/raw"))).toBe(false);
  await user.click(within(details).getByRole("button", { name: /I understand/ }));
  expect(await within(details).findByText("RAW STEP TEXT")).toBeInTheDocument();
  await user.click(within(details).getByRole("button", { name: "Hide raw text" }));
  expect(screen.queryByText("RAW STEP TEXT")).not.toBeInTheDocument();

  // Export with raw text is an explicit, warned choice.
  await user.click(screen.getByRole("button", { name: "Export" }));
  expect(screen.getByRole("link", { name: "JSON" })).toHaveAttribute("href", "/api/traces/abc/export?format=json");
  await user.click(screen.getByLabelText("Include raw text in export"));
  expect(screen.getByRole("link", { name: "JSON" })).toHaveAttribute(
    "href", "/api/traces/abc/export?format=json&include_raw=true");
  expect(screen.getByText(/unedited model output/)).toBeInTheDocument();
});
