import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import { TRACE } from "./testTrace";

vi.mock("./components/GraphView", () => ({ GraphView: () => null }));

afterEach(() => vi.restoreAllMocks());

it("says how many runs an import opened and what was not checked", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ ...TRACE, series: { opened: 3, failed: 1 } })),
  );
  render(<App initialLang="en" />);
  await userEvent.type(screen.getByLabelText(/Paste model output/), "x");
  await userEvent.click(screen.getByRole("button", { name: "Read" }));
  expect(await screen.findByText(/Runs opened: 3/)).toHaveTextContent("Unreadable, so not checked: 1.");
  await userEvent.click(screen.getByRole("button", { name: "Dismiss message" }));
  expect(screen.queryByText(/Runs opened/)).toBeNull();
});
