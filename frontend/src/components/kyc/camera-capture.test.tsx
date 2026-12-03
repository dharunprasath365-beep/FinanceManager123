import { describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { renderWithIntl } from "@/test/render-with-intl";
import { CameraCapture } from "@/components/kyc/camera-capture";
import { KycStatusBadge } from "@/components/kyc/kyc-status-badge";

describe("CameraCapture", () => {
  it("disables capture until consent is recorded", () => {
    renderWithIntl(<CameraCapture disabled onCapture={vi.fn()} />);
    expect(screen.getByRole("button", { name: /start camera/i })).toBeDisabled();
  });

  it("shows a clear error when camera permission is denied", async () => {
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: { getUserMedia: vi.fn().mockRejectedValue(new Error("denied")) },
    });

    renderWithIntl(<CameraCapture onCapture={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: /start camera/i }));

    await waitFor(() => {
      expect(screen.getByText(/camera access was denied/i)).toBeInTheDocument();
    });
  });
});

describe("KycStatusBadge", () => {
  it("translates verification statuses", () => {
    renderWithIntl(<KycStatusBadge status="manual_review_required" />);
    expect(screen.getByText(/manual review required/i)).toBeInTheDocument();
  });
});
