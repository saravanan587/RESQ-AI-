import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { NAV_ITEMS, Sidebar } from "../components/Layout/Sidebar";

describe("Sidebar navigation", () => {
  it("renders all 10 required command centre sections and marks active page", () => {
    const onSelect = vi.fn();
    render(
      <Sidebar
        activeSection="geospatial"
        onSelect={onSelect}
        isOpenMobile={false}
        onCloseMobile={vi.fn()}
      />
    );

    expect(NAV_ITEMS).toHaveLength(10);
    for (const item of NAV_ITEMS) {
      expect(screen.getByRole("button", { name: item.label })).toBeInTheDocument();
    }

    const activeBtn = screen.getByRole("button", { name: "Geospatial Intelligence" });
    expect(activeBtn).toHaveAttribute("aria-current", "page");

    fireEvent.click(screen.getByRole("button", { name: "Risk Prioritisation" }));
    expect(onSelect).toHaveBeenCalledWith("risk");
  });
});
