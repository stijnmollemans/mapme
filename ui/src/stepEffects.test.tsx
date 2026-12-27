import { render, screen, within } from "@testing-library/react";
import { DetailPanel } from "./components/DetailPanel";
import { compareInfluence, effectOf } from "./internals";
import { TRACE } from "./testTrace";
import type { TraceView } from "./types";

const [a, b, c] = TRACE.nodes.map((n) => n.id);
const OLD: TraceView = {
  ...TRACE,
  internals: { graphs: [], step_influence: { [c]: [{ step: a, share: 0.3 }, { step: b, share: 0.7 }] } },
};
const WITH: TraceView = {
  ...OLD,
  internals: { ...OLD.internals!, step_effects: { [c]: { probability: 0.15, without: { [a]: 0.94, [b]: 0.0003 } } } },
};

it.each([
  [0.15, 0.94, "opposes"], [0.15, 0.18, "little"], [0.15, 0.0003, "helps"],
  [0.998, 0.999, "little"], [0, 0, "little"], [1, 0, "helps"],
])("compares the odds with and without a step (L2): %d, %d", (p, without, effect) => {
  expect(effectOf(p, without)).toBe(effect);
});

it("shows whether a step helps or works against the answer", () => {
  expect(compareInfluence(WITH, c, WITH.internals!.step_influence[c]).map((r) => r.effect))
    .toEqual([null, "opposes", "helps"]);
  render(<DetailPanel trace={WITH} lang="en" nodeId={c} onSelect={() => {}} onTrace={() => {}} onError={() => {}} />);
  const section = screen.getByRole("region", { name: "Internal influence" });
  const rows = within(section).getAllByRole("row");
  expect(rows[2]).toHaveTextContent("works against 15% → 94%");
  expect(rows[3]).toHaveTextContent("helps 15% → 0%");
  expect(section).not.toHaveTextContent("old weighting");
});

it("marks an analysis with the old weighting (L5)", () => {
  render(<DetailPanel trace={OLD} lang="en" nodeId={c} onSelect={() => {}} onTrace={() => {}} onError={() => {}} />);
  const section = screen.getByRole("region", { name: "Internal influence" });
  expect(section).toHaveTextContent("old weighting");
  expect(within(section).queryByRole("columnheader", { name: "Effect" })).toBeNull();
});
