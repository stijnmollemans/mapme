import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { DetailPanel } from "./components/DetailPanel";
import { ListView } from "./components/ListView";
import { TRACE } from "./testTrace";

// Found with NVDA: the whole panel was a live region, so every step was read with all its fields,
// in a jumbled order, on top of the step itself.
const nothing = () => {};
const panel = (nodeId: string) => (
  <DetailPanel trace={TRACE} lang="nl" nodeId={nodeId} onSelect={nothing} onTrace={nothing}
    onError={nothing} />
);

test("a screen reader hears the chosen step, not every field of the panel", () => {
  const { rerender } = render(panel(TRACE.nodes[0]!.id));
  expect(screen.getByRole("complementary")).not.toHaveAttribute("aria-live");
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
  rerender(panel(TRACE.nodes[1]!.id));
  expect(screen.getByRole("status")).toHaveTextContent(
    `Stap 2 van ${TRACE.nodes.length}`);
  expect(screen.getByRole("status")).toHaveTextContent(TRACE.nodes[1]!.summary);
});

test("the list reads its own steps, so the panel stays silent", async () => {
  const both = (nodeId: string) => (
    <>
      <ListView trace={TRACE} lang="nl" selected={nodeId} onSelect={nothing} label="Lijst" />
      {panel(nodeId)}
    </>
  );
  const { rerender } = render(both(TRACE.nodes[0]!.id));
  await userEvent.tab();
  expect(screen.getByRole("listbox")).toHaveFocus();
  rerender(both(TRACE.nodes[1]!.id));
  expect(screen.getByRole("status")).toBeEmptyDOMElement();
});
