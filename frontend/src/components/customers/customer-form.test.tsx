import { describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { renderWithIntl } from "@/test/render-with-intl";
import { CustomerForm } from "@/components/customers/customer-form";

describe("CustomerForm", () => {
  it("shows validation errors for missing and malformed fields", async () => {
    renderWithIntl(<CustomerForm onSubmit={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: /save/i }));

    await waitFor(() => {
      expect(screen.getAllByText(/required|valid 10-digit/i).length).toBeGreaterThan(0);
    });
  });

  it("submits a valid customer payload", async () => {
    const onSubmit = vi.fn();
    renderWithIntl(<CustomerForm onSubmit={onSubmit} />);

    fireEvent.change(screen.getByLabelText(/full name/i), { target: { value: "Arun Kumar" } });
    fireEvent.change(screen.getByLabelText(/phone number/i), { target: { value: "9876543210" } });
    fireEvent.change(screen.getByLabelText(/^address$/i), { target: { value: "12, Anna Nagar" } });
    fireEvent.change(screen.getByLabelText(/^city$/i), { target: { value: "Chennai" } });
    fireEvent.change(screen.getByLabelText(/^state$/i), { target: { value: "Tamil Nadu" } });
    fireEvent.change(screen.getByLabelText(/pin code/i), { target: { value: "600040" } });
    fireEvent.click(screen.getByRole("button", { name: /save/i }));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith(
        expect.objectContaining({ full_name: "Arun Kumar", phone: "9876543210" }),
      );
    });
  });
});
