import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { FiguresPanel } from "./components/FiguresPanel";
import { TRACE } from "./testTrace";

afterEach(cleanup);

test("groups the figures by origin, doubtful first, and links to the step", () => {
  const onSelect = vi.fn();
  const trace = { ...TRACE, figures: { unused: ["12"], answer: [
    { value: "17", origin: "question" as const, node_id: null },
    { value: "42", origin: "calculated" as const, node_id: "n2" },
    { value: "43", origin: "answer_calculated" as const, node_id: null },
    { value: "99", origin: "answer" as const, node_id: null },
  ] } };
  render(<FiguresPanel trace={trace} lang="nl" onSelect={onSelect} />);
  const panel = screen.getByRole("region", { name: "Herkomst van de cijfers" });
  expect([...panel.querySelectorAll("dt")].map((e) => e.textContent)).toEqual([
    "Alleen in het antwoord", "Berekend en nagerekend", "Uit de vraag", "Uit de vraag, maar niet gebruikt",
  ]);
  fireEvent.click(within(panel).getByRole("button", { name: "stap 2" }));
  expect(onSelect).toHaveBeenCalledWith("n2");
});

test("stays away without figures", () => {
  const { container } = render(<FiguresPanel trace={TRACE} lang="en" onSelect={() => {}} />);
  expect(container.innerHTML).toBe("");
});
