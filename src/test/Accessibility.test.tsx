import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AccessibleTable } from "../components/common/AccessibleTable";
import { ErrorBanner } from "../components/common/ErrorBanner";

describe("Accessibility primitives", () => {
  it("renders semantic table headers and screen-reader caption", () => {
    render(
      <AccessibleTable
        caption="Detection summary table"
        rows={[{ id: "1", name: "Person", conf: "92%" }]}
        rowKey={(r) => r.id}
        columns={[
          { key: "name", header: "Object", render: (r) => r.name },
          { key: "conf", header: "Confidence", render: (r) => r.conf },
        ]}
      />
    );
    expect(screen.getByText("Detection summary table")).toBeInTheDocument();
    const headers = screen.getAllByRole("columnheader");
    expect(headers).toHaveLength(2);
    expect(headers[0]).toHaveAttribute("scope", "col");
  });

  it("renders alert role for screen-reader error notifications", () => {
    render(<ErrorBanner message="Upload rejected" />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveAttribute("aria-live", "assertive");
    expect(alert).toHaveTextContent("Upload rejected");
  });
});
