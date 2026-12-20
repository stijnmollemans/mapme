import { parseSSE } from "./api";
import { relationsOf, toElements } from "./graph";
import { EDGE_LABELS, NODE_LABELS, STRINGS } from "./i18n";
import { TRACE } from "./testTrace";

describe("parseSSE", () => {
  it("parses complete events and keeps the rest", () => {
    const input = 'event: thinking\ndata: {"text":"a"}\n\nevent: answer\ndata: {"text":"b"}\n\nevent: tr';
    const { events, rest } = parseSSE(input);
    expect(events).toEqual([
      { event: "thinking", data: { text: "a" } },
      { event: "answer", data: { text: "b" } },
    ]);
    expect(rest).toBe("event: tr");
  });
});

describe("graph", () => {
  it("builds nodes with type labels and edges in reading order", () => {
    const els = toElements(TRACE, "nl");
    expect(els[0].data.label).toBe("1. Herformulering\nUser wants 17+25");
    const edge = els.find((e) => e.data.id === "e0")!;
    expect([edge.data.source, edge.data.target]).toEqual(["n1", "n2"]);
  });

  it("lists relations in both directions", () => {
    expect(relationsOf(TRACE, "n2").map((r) => r.outgoing)).toEqual([true, false]);
  });
});

describe("i18n", () => {
  it("has every key and label in both languages", () => {
    expect(Object.keys(STRINGS.en).sort()).toEqual(Object.keys(STRINGS.nl).sort());
    expect(Object.keys(NODE_LABELS.en)).toEqual(Object.keys(NODE_LABELS.nl));
    expect(Object.keys(EDGE_LABELS.en)).toEqual(Object.keys(EDGE_LABELS.nl));
  });
});

describe("annotation flags", () => {
  it("shows unique labels in the node label", async () => {
    const { flags } = await import("./graph");
    expect(flags([{ text: "", label: "error" }, { text: "x", label: "error" }, { text: "y", label: null }], "nl"))
      .toBe(" [fout]");
  });
});
