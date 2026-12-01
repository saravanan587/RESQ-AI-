import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DisasterAnalysisView } from "../components/Analysis/DisasterAnalysisView";

describe("DisasterAnalysisView upload form validation", () => {
  it("blocks submission when no file is selected", () => {
    const onError = vi.fn();
    const onComplete = vi.fn();
    render(<DisasterAnalysisView onAnalysisComplete={onComplete} onError={onError} />);

    fireEvent.click(screen.getByRole("button", { name: /Run Disaster Analysis/i }));
    expect(onError).toHaveBeenCalledWith(
      expect.stringMatching(/select a primary image or video file/i)
    );
    expect(onComplete).not.toHaveBeenCalled();
  });

  it("switches to Before & After Pair mode and requires second file", () => {
    const onError = vi.fn();
    render(<DisasterAnalysisView onAnalysisComplete={vi.fn()} onError={onError} />);

    fireEvent.click(screen.getByRole("tab", { name: /Before & After Pair/i }));
    const fileInput = screen.getByLabelText(/Before-Disaster Image/i);
    const dummyFile = new File(["dummy"], "before.jpg", { type: "image/jpeg" });
    fireEvent.change(fileInput, { target: { files: [dummyFile] } });

    fireEvent.click(screen.getByRole("button", { name: /Run Disaster Analysis/i }));
    expect(onError).toHaveBeenCalledWith(
      expect.stringMatching(/both a Before image and an After disaster image/i)
    );
  });
});
