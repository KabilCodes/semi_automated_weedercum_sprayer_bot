import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ForgotPasswordPage } from "@/pages/auth/ForgotPasswordPage";
import { LoginPage } from "@/pages/auth/LoginPage";
import { RegisterPage } from "@/pages/auth/RegisterPage";

describe("Auth pages", () => {
  it("validates login email and password fields", async () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/Enter a valid email address/i)).toBeInTheDocument();
    expect(screen.getByText(/Password is required/i)).toBeInTheDocument();
  });

  it("explains Viewer role on public registration page", () => {
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>,
    );
    expect(screen.getByText(/Viewer \(read-only\) access/i)).toBeInTheDocument();
  });

  it("displays dev console notice when SMTP is unset on forgot password", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            message:
              "If an active account matches that email, a single-use password reset link has been generated. Development mode: SMTP is not configured, so the reset link was printed to the server console.",
            dev_console_delivery: true,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    render(
      <MemoryRouter>
        <ForgotPasswordPage />
      </MemoryRouter>,
    );
    await userEvent.type(screen.getByLabelText(/Account email/i), "test@example.com");
    await userEvent.click(screen.getByRole("button", { name: /Send reset link/i }));
    expect(await screen.findByText(/printed to the server console/i)).toBeInTheDocument();
    vi.unstubAllGlobals();
  });
});
