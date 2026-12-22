import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { SavedNotice } from "./components/SavedNotice";

const report = (path: string | null) =>
  act(() => { window.dispatchEvent(new CustomEvent("mapme:saved", { detail: { path } })); });

test("the desktop app tells where an export was saved", async () => {
  render(<SavedNotice lang="nl" />);
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
  report("/Users/a/Downloads/mapme-1.pdf");
  expect(screen.getByRole("status")).toHaveTextContent("Bewaard als /Users/a/Downloads/mapme-1.pdf");
  await userEvent.click(screen.getByRole("button", { name: "Melding sluiten" }));
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
});

test("a failed export is reported too", () => {
  render(<SavedNotice lang="en" />);
  report(null);
  expect(screen.getByRole("status")).toHaveTextContent("The export could not be saved.");
});
