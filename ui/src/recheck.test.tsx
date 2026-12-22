import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { DetailPanel } from "./components/DetailPanel";
import { filterGraph } from "./internals";
import type { AttributionGraph, TraceView } from "./types";

test("a graph with hundreds of thousands of links can be filtered", () => {
  const links = Array.from({ length: 300_000 }, (_, i) => ({
    source: "a", target: "b", weight: i === 0 ? 1 : 0.01,
  }));
  const graph = { metadata: {}, nodes: [], links } as unknown as AttributionGraph;
  expect(filterGraph(graph, 0.1).links).toHaveLength(1);
});

test("internal influence is not offered without the raw text it needs", () => {
  const trace = {
    id: "t", schema: "mapme.trace/1", prompt: "q", thinking: "", answer: "x", has_raw: false,
    meta: { model: "m", adapter: "import", params: {}, created: "", disclaimer: "", remote: false },
    nodes: [{ id: "n1", type: "derivation", span: [0, 0], summary: "One.",
              summary_source: "heuristic", tokens: null, annotations: [] }],
    edges: [],
  } as unknown as TraceView;
  const noop = () => {};
  render(<DetailPanel trace={trace} lang="nl" nodeId="n1" onSelect={noop} onTrace={noop}
    onError={noop} />);
  expect(screen.queryByRole("region", { name: "Interne invloed" })).toBeNull();
});
