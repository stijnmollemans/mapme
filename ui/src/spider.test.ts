import { CENTER_ID, spiderPositions, toSpiderElements } from "./graph";
import { TRACE } from "./testTrace";

describe("spider layout", () => {
  it("starts at the top and goes clockwise on one ring", () => {
    const p = spiderPositions(4);
    expect(p[0]).toEqual({ x: 0, y: -260 });
    expect(p[1]).toEqual({ x: 260, y: 0 });
    expect(new Set(p.map(({ x, y }) => Math.round(Math.hypot(x, y))))).toEqual(new Set([260]));
  });

  it("winds outward as a spiral for long traces", () => {
    const r = spiderPositions(20).map(({ x, y }) => Math.hypot(x, y));
    expect(r[19]).toBeGreaterThan(r[0] * 2);
    r.slice(1).forEach((v, i) => expect(v).toBeGreaterThan(r[i]));
  });

  it("puts the question in the centre with a spoke to every step", () => {
    const els = toSpiderElements(TRACE, "en", "Question");
    const center = els.find((e) => e.data.id === CENTER_ID)!;
    expect(center.data.label).toBe("Question\n17+25?");
    expect(center.position).toEqual({ x: 0, y: 0 });
    expect(els.filter((e) => e.data.type === "spoke")).toHaveLength(TRACE.nodes.length);
    expect(els.find((e) => e.data.id === "n1")!.position).toEqual({ x: 0, y: -260 });
  });
});
