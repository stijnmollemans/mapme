import { CENTER_ID, collapsePhases, phaseId, phasesOf, toSpiderElements } from "./graph";
import { TRACE } from "./testTrace";
import type { TraceView } from "./types";

const LONG: TraceView = {
  ...TRACE,
  nodes: [
    { ...TRACE.nodes[0], id: "n1", type: "rephrase" },
    { ...TRACE.nodes[0], id: "n2", type: "derivation" },
    { ...TRACE.nodes[0], id: "n3", type: "correction" },
    { ...TRACE.nodes[0], id: "n4", type: "check" },
    { ...TRACE.nodes[0], id: "n5", type: "tangent" },
    { ...TRACE.nodes[0], id: "n6", type: "conclusion" },
  ],
  edges: [
    { source: "n2", target: "n1", type: "follows_from" },
    { source: "n3", target: "n2", type: "corrects" },
    { source: "n4", target: "n3", type: "refers_to" },
    { source: "n5", target: "n4", type: "alternative_to" },
    { source: "n6", target: "n5", type: "follows_from" },
  ],
};

describe("phases", () => {
  it("starts a new phase at each correction or tangent", () => {
    expect(phasesOf(LONG).map((p) => [p.kind, p.nodeIds])).toEqual([
      ["start", ["n1", "n2"]],
      ["correction", ["n3", "n4"]],
      ["tangent", ["n5", "n6"]],
    ]);
  });

  it("starts with a set-up phase even when the first step is a correction", () => {
    const t = { ...LONG, nodes: LONG.nodes.slice(2) };
    expect(phasesOf(t)[0]).toMatchObject({ kind: "start", nodeIds: ["n3", "n4"] });
  });

  it("collapses a phase into one node and reroutes its edges", () => {
    const els = collapsePhases(
      toSpiderElements(LONG, "en", "Question"), phasesOf(LONG), new Set([2]), (p) => `P${p.index}`,
    );
    const ids = els.map((e) => e.data.id);
    expect(ids).not.toContain("n3");
    expect(ids).not.toContain("n4");
    const phase = els.find((e) => e.data.id === phaseId(2))!;
    expect(phase.data.label).toBe("P2");
    const edges = els.filter((e) => e.data.source !== undefined)
      .map((e) => `${e.data.source}>${e.data.target}:${e.data.type}`);
    expect(edges).toContain(`n2>${phaseId(2)}:corrects`);
    expect(edges).toContain(`${phaseId(2)}>n5:alternative_to`);
    expect(edges).toContain(`${CENTER_ID}>${phaseId(2)}:spoke`);
    expect(edges.filter((e) => e.startsWith(`${CENTER_ID}>${phaseId(2)}`))).toHaveLength(1);
    expect(edges.some((e) => e.startsWith(`${phaseId(2)}>${phaseId(2)}`))).toBe(false);
    // Every edge points at an existing node, and nodes come before edges.
    const nodeIds = new Set(els.filter((e) => e.data.source === undefined).map((e) => e.data.id));
    els.filter((e) => e.data.source !== undefined)
      .forEach((e) => expect(nodeIds.has(e.data.source) && nodeIds.has(e.data.target)).toBe(true));
    const firstEdge = els.findIndex((e) => e.data.source !== undefined);
    expect(els.slice(firstEdge).every((e) => e.data.source !== undefined)).toBe(true);
  });

  it("changes nothing when no phase is collapsed", () => {
    const els = toSpiderElements(LONG, "en", "Question");
    expect(collapsePhases(els, phasesOf(LONG), new Set(), () => "")).toBe(els);
  });
});
