import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { RunForm } from "./components/Sources";

it("asks for consent again when the server address changes (N1)", async () => {
  const user = userEvent.setup();
  render(<RunForm lang="en" onTrace={() => {}} onError={() => {}} />);
  const server = screen.getByLabelText(/Server URL/);
  await user.type(server, "https://gpu.example.com");
  await user.click(screen.getByLabelText(/I agree/));
  expect(screen.getByLabelText(/I agree/)).toBeChecked();

  await user.clear(server);
  await user.type(server, "https://other.example.org");
  expect(screen.getByLabelText(/I agree/)).not.toBeChecked();
  expect(screen.getByRole("button", { name: "Start" })).toBeDisabled();
});
