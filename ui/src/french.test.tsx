import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import samples from "../demo/samples.json";
import App from "./App";
import { DISCLAIMERS_FR } from "./fr";
import { inLanguage, LANGUAGES, preferredLanguage, STRINGS, type Key, type Lang } from "./i18n";
import { SAMPLE } from "./sample";
import { describeSignal } from "./signals";
import { TRACE } from "./testTrace";

test("the interface switches to French", async () => {
  render(<App initialLang="nl" />);
  await userEvent.selectOptions(screen.getByLabelText("Taal"), "Français");
  expect(screen.getByRole("button", { name: "Voir un exemple" })).toBeInTheDocument();
  expect(screen.getByLabelText("Langue")).toHaveValue("fr");
});

test("the browser decides the first language, with English as fallback", () => {
  expect(preferredLanguage(["fr-BE", "nl"])).toBe("fr");
  expect(preferredLanguage(["de-DE", "nl-BE"])).toBe("nl");
  expect(preferredLanguage(["de"])).toBe("en");
  expect(preferredLanguage([])).toBe("en");
});

test("signals and disclaimers are in French", () => {
  const id = TRACE.nodes[0]!.id;
  expect(describeSignal({ kind: "repeated", node_id: id, related: id, expression: null, expected: null, count: 2 },
    TRACE, "fr")).toBe("Répète l'étape 1 (2×)");
  const [english, french] = Object.entries(DISCLAIMERS_FR)[0]!;
  expect(inLanguage(`Nederlands. / ${english}`, "fr")).toBe(french);
  expect(inLanguage("Onbekend. / Unknown.", "fr")).toBe("Unknown.");
});

test("no French text was left in English or Dutch", () => {
  const sentences = (Object.keys(STRINGS.fr) as Key[]).filter((k) => STRINGS.fr[k].split(" ").length > 3);
  for (const key of sentences) {
    expect(STRINGS.fr[key], key).not.toBe(STRINGS.en[key]);
    expect(STRINGS.fr[key], key).not.toBe(STRINGS.nl[key]);
  }
});

test("the demo has the built-in example of every language", () => {
  const texts = samples.traces.map((s) => s.text);
  for (const lang of Object.keys(LANGUAGES) as Lang[]) expect(texts).toContain(SAMPLE[lang].text);
});
