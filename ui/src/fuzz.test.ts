// Property-based tests: random input instead of hand-picked examples.
import * as fc from "fast-check";
import { parseSSE, type StreamEvent } from "./api";
import { matchingSteps, NO_FILTER } from "./signals";
import { TRACE } from "./testTrace";

const anyText = fc.string({ unit: "binary" });
const streamEvent = fc.record({
  event: fc.constantFrom("thinking" as const, "answer" as const),
  data: fc.record({ text: anyText }),
});

describe("parseSSE with random input", () => {
  it("returns the same events wherever the network cuts the stream", () => {
    fc.assert(fc.property(fc.array(streamEvent), fc.array(fc.nat()), (events, cuts) => {
      const wire = events.map((e) => `event: ${e.event}\ndata: ${JSON.stringify(e.data)}\n\n`).join("");
      const at = [...new Set(cuts.map((c) => c % (wire.length + 1)))].sort((a, b) => a - b);
      const received: StreamEvent[] = [];
      let buffer = "";
      [...at, wire.length].forEach((end, i) => {
        const parsed = parseSSE(buffer + wire.slice(i ? at[i - 1] : 0, end));
        buffer = parsed.rest;
        received.push(...parsed.events);
      });
      expect(received).toEqual(events);
      expect(buffer).toBe("");
    }));
  });
});

describe("matchingSteps with random input", () => {
  it("finds only steps of the trace, whatever the user types", () => {
    const ids = new Set(TRACE.nodes.map((n) => n.id));
    fc.assert(fc.property(anyText, (text) => {
      const found = matchingSteps(TRACE, { ...NO_FILTER, text });
      expect([...(found ?? [])].every((id) => ids.has(id))).toBe(true);
    }));
  });
});
