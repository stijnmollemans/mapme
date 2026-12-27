import { render, screen } from "@testing-library/react";
import { DetailPanel } from "./components/DetailPanel";
import { FiguresPanel } from "./components/FiguresPanel";
import { phasesOf, phaseTitle, typeName } from "./graph";
import type { Lang } from "./i18n";
import { describeSignal, matchingSteps, NO_FILTER } from "./signals";
import { TRACE } from "./testTrace";
import type { TraceView } from "./types";

const base = TRACE.nodes[0]!;
const RUN: TraceView = {
  ...TRACE,
  nodes: [
    { ...base, id: "n1", type: "derivation", turn: 1 },
    { ...base, id: "n2", type: "tool_call", summary: "get_price(id=1)", turn: 1,
      tool: { name: "get_price", error: false } },
    { ...base, id: "n3", type: "tool_result", summary: "timeout", turn: 1,
      tool: { name: "get_price", error: true } },
    { ...base, id: "n4", type: "correction", turn: 2 },
    { ...base, id: "n5", type: "message", turn: 3, role: "user" },
  ],
  edges: [{ source: "n3", target: "n2", type: "result_of" }],
  signals: [{ kind: "tool_error", node_id: "n3", related: null, expression: null, expected: null, count: null }],
  figures: { answer: [{ value: "42", origin: "tool", node_id: "n3" }], unused: [] },
};

const details = (nodeId: string, lang: Lang = "en") => render(
  <DetailPanel trace={RUN} lang={lang} nodeId={nodeId} onSelect={() => {}} onTrace={() => {}}
    onVariant={() => {}} onError={() => {}} />,
);

describe("agent runs", () => {
  it("groups the steps by turn, not by correction", () => {
    const phases = phasesOf(RUN);
    expect(phases.map((p) => p.nodeIds)).toEqual([["n1", "n2", "n3"], ["n4"], ["n5"]]);
    expect(phases.map((p) => phaseTitle(p, "nl"))).toEqual(["Beurt 1", "Beurt 2", "Beurt 3"]);
  });

  it("names the tool or the writer of a step", () => {
    expect(typeName(RUN.nodes[2]!, "nl")).toBe("Toolresultaat · get_price");
    expect(typeName(RUN.nodes[4]!, "fr")).toBe("Message · utilisateur");
    expect(typeName(RUN.nodes[0]!, "en")).toBe("Derivation");
  });

  it("shows turn, tool and error, without a type to correct", () => {
    details("n3");
    expect(screen.getByText("get_price")).toBeInTheDocument();
    expect(screen.getByText(/The tool gave back an error/)).toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: "Correct type" })).toBeNull();
  });

  it("offers only reasoning types and no what-if for a reasoning step", () => {
    details("n1");
    const options = [...screen.getByRole("combobox", { name: "Correct type" }).children];
    expect(options).toHaveLength(7);
    expect(screen.queryByText(/What if/)).toBeNull();
  });

  it("finds steps by the name of the tool", () => {
    expect([...matchingSteps(RUN, { ...NO_FILTER, text: "get_price" })!]).toEqual(["n2", "n3"]);
  });

  it("names tool results as the origin of a figure in every language", () => {
    render(<FiguresPanel trace={RUN} lang="nl" onSelect={() => {}} />);
    expect(screen.getByText("Uit een toolresultaat")).toBeInTheDocument();
    for (const lang of ["nl", "en", "fr"] as const) {
      expect(describeSignal(RUN.signals![0]!, RUN, lang)).not.toBe("");
    }
  });
});
