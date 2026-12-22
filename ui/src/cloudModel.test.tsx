import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { RunForm } from "./components/Sources";

it("asks consent for a cloud model of Ollama", async () => {
  const user = userEvent.setup();
  render(<RunForm lang="nl" onTrace={vi.fn()} onError={vi.fn()} />);
  await user.type(screen.getByLabelText("Vraag"), "1+1?");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  await user.clear(screen.getByLabelText("Model"));
  await user.type(screen.getByLabelText("Model"), "gemma4:cloud");
  expect(screen.getByRole("alert")).toHaveTextContent("Externe server");
  expect(screen.getByRole("button", { name: "Start" })).toBeDisabled();
  await user.click(screen.getByRole("checkbox"));
  expect(screen.getByRole("button", { name: "Start" })).toBeEnabled();
});
