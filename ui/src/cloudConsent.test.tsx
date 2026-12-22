import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { RunForm } from "./components/Sources";

it("asks consent again for another cloud model", async () => {
  const user = userEvent.setup();
  render(<RunForm lang="nl" onTrace={vi.fn()} onError={vi.fn()} />);
  const model = screen.getByLabelText("Model");
  await user.clear(model);
  await user.type(model, "gemma4:cloud");
  await user.click(screen.getByRole("checkbox"));
  expect(screen.getByRole("checkbox")).toBeChecked();
  await user.clear(model);
  await user.type(model, "kimi-k2.5:cloud");
  expect(screen.getByRole("checkbox")).not.toBeChecked();
});
