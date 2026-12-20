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

  expect(screen.getByRole("link", { name: "GRAPHML" })).toHaveAttribute(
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
