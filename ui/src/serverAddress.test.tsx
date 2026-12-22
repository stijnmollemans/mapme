import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { RunForm } from "./components/Sources";

afterEach(() => vi.unstubAllGlobals());

function fill(address: string) {
  const noop = () => {};
  render(<RunForm lang="nl" onTrace={noop} onError={noop} />);
  fireEvent.change(screen.getByPlaceholderText("http://localhost:11434"), { target: { value: address } });
  fireEvent.change(screen.getByLabelText("Vraag"), { target: { value: "Hoi" } });
}

test("localhost without http:// is local and works", () => {
  const fetch = vi.fn(() => new Promise(() => {}));
  vi.stubGlobal("fetch", fetch);
  fill("localhost:11434");
  expect(screen.queryByRole("alert")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Start" }));
  const [, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
  expect(JSON.parse(init.body as string).base_url).toBe("http://localhost:11434");
});

test("another computer without http:// still asks for consent", () => {
  fill("192.168.1.5:11434");
  expect(screen.getByRole("alert")).toBeTruthy();
  expect((screen.getByRole("button", { name: "Start" }) as HTMLButtonElement).disabled).toBe(true);
});
