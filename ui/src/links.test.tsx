import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { DetailPanel } from "./components/DetailPanel";
import { bendAround, linkPositions, toElements, trailOf } from "./graph";
import { TRACE } from "./testTrace";
import type { TraceView } from "./types";

const node = TRACE.nodes[0]!;
const trace: TraceView = {
  ...TRACE,
  nodes: ["n1", "n2", "n3", "n4"].map((id) => ({ ...node, id, annotations: [] })),
  edges: [
    { source: "n2", target: "n1", type: "follows_from", basis: "figure", on: ["7.95"] },
    { source: "n3", target: "n2", type: "follows_from", basis: "order", on: [] },
    { source: "n4", target: "n2", type: "follows_from", basis: "figure", on: ["7.95"] },
  ],
};

it("follows the trail through steps with evidence, not through the reading order (V6)", () => {
  expect(trailOf(trace, "n4")).toEqual(["n1", "n2"]);
  expect(trailOf(trace, "n3")).toEqual([]);
  expect(toElements(trace, "en").find((e) => e.data.id === "e1")!.data.basis).toBe("order");
});

it("says why a relation is there, and when none was found (V4, V5)", () => {
  const props = { trace, lang: "en" as const, onSelect: vi.fn(), onTrace: vi.fn(), onError: vi.fn() };
  const { rerender } = render(<DetailPanel {...props} nodeId="n4" />);
  expect(screen.getByRole("complementary")).toHaveTextContent("follows from #2 (figure 7.95)");
  expect(screen.getByRole("complementary")).toHaveTextContent("Builds on#1#2");
  rerender(<DetailPanel {...props} nodeId="n3" />);
  expect(screen.getByRole("complementary")).toHaveTextContent("comes after #2 (no link found)");
});

it("puts steps that do not build on each other side by side", () => {
  const [n1, n2, n3, n4] = linkPositions({
    ...trace,
    edges: [
      { source: "n2", target: "n1", type: "follows_from", basis: "figure" },
      { source: "n3", target: "n2", type: "follows_from", basis: "order" },
      { source: "n4", target: "n3", type: "follows_from", basis: "figure" },
      { source: "n4", target: "n2", type: "follows_from", basis: "figure" },
    ],
  });
  expect(n3!.y).toBe(n1!.y); // a column of its own
  expect(n3!.x).toBeGreaterThan(n1!.x);
  expect(n2!.y).toBeGreaterThan(n1!.y);
  expect(n4!.y).toBeGreaterThan(n2!.y);
});

it("keeps a reasoning without any link in one column", () => {
  const edges = ["n2", "n3", "n4"].map((source, i) => (
    { source, target: `n${i + 1}`, type: "follows_from" as const, basis: "order" as const }));
  expect(new Set(linkPositions({ ...trace, edges }).map((p) => p.x))).toEqual(new Set([0]));
});

it("bends a link around the question in the centre, and leaves the others alone", () => {
  expect(bendAround({ x: 0, y: -300 }, { x: 300, y: 0 })).toBe(-60);
  // Passes 10 below the centre from left to right: must bow at least 100 further down.
  expect(bendAround({ x: -300, y: 10 }, { x: 300, y: 10 })).toBeGreaterThan(200);
  expect(bendAround({ x: -300, y: -10 }, { x: 300, y: -10 })).toBeLessThan(-200);
});
