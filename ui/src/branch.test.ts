import { expect, test } from "vitest";
import { branchOf, remember, sameQuestion } from "./compare";
import { TRACE } from "./testTrace";

const variant = (id: string) => ({
  ...TRACE, id, meta: { ...TRACE.meta, params: { branch: { from: "abc", step: 2, mode: "again" } } },
});

test("a variant is not counted as another run of the question", () => {
  const history = [TRACE, { ...TRACE, id: "run2" }, variant("v1")];
  expect(sameQuestion(history, TRACE).map((t) => t.id)).toEqual(["abc", "run2"]);
  expect(sameQuestion(history, variant("v1"))).toEqual([]);
  expect(branchOf(variant("v1"))?.step).toBe(2);
  expect(branchOf({ ...TRACE, meta: { ...TRACE.meta, params: { branch: "odd" } } })).toBeNull();
});

test("the open trace stays in the history when its variants fill it", () => {
  let history = [TRACE];
  for (let i = 0; i < 12; i += 1) history = remember(history, variant(`v${i}`), 10, "abc");
  expect(history).toHaveLength(10);
  expect(history[0]!.id).toBe("abc");
  expect(history.at(-1)!.id).toBe("v11");
});
