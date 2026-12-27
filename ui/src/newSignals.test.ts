import { describeSignal } from "./signals";
import { TRACE } from "./testTrace";
import type { Signal } from "./types";

const signal = (kind: Signal["kind"], expression: string, expected: string): Signal => ({
  kind, node_id: "n1", related: null, expression, expected, count: null,
});

it("describes the signals of spec-fouten in every language", () => {
  const all = [
    signal("comparison", "9.11 > 9.9", "9.11 < 9.9"),
    signal("equation", "3x = 15 → x = 6", "x = 5"),
    signal("misquoted", "84", "48"),
  ];
  for (const lang of ["nl", "en", "fr"] as const) {
    for (const s of all) {
      const text = describeSignal(s, TRACE, lang);
      expect(text).toContain(s.expression);
      expect(text).toContain(s.expected);
    }
  }
});
