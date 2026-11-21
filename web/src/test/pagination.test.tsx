import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Pagination } from "@/components/ui/Navigation";

describe("server table pagination", () => {
  it("shows the row range and changes page size and page", () => {
    const onPage = vi.fn();
    const onPageSizeChange = vi.fn();
    render(<Pagination page={2} pageSize={25} total={68} onPage={onPage} onPageSizeChange={onPageSizeChange} noun="records" />);

    expect(screen.getByText("26–50 of 68 records")).toBeInTheDocument();
    expect(screen.getByText("Page 2 of 3")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(onPage).toHaveBeenCalledWith(3);
    fireEvent.change(screen.getByRole("combobox", { name: "Rows per page" }), { target: { value: "50" } });
    expect(onPageSizeChange).toHaveBeenCalledWith(50);
  });

  it("disables unavailable and loading navigation", () => {
    const { rerender } = render(<Pagination page={1} pageSize={25} total={25} onPage={() => undefined} loading />);
    expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next page" })).toBeDisabled();
    rerender(<Pagination page={1} pageSize={25} total={25} onPage={() => undefined} />);
    expect(screen.getByRole("button", { name: "Next page" })).toBeDisabled();
  });
});
