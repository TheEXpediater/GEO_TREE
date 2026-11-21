import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Pagination, Table, Td, Th } from "@/components/ui/Navigation";
import { sortModelHistory } from "@/features/mobile/ModelTab";

describe("shared table regression", () => {
  it("keeps semantic headers before rows in a horizontally bounded viewport", () => {
    render(
      <Table label="Example records">
        <thead><tr><Th>Name</Th></tr></thead>
        <tbody><tr><Td>First record</Td></tr></tbody>
      </Table>,
    );

    const region = screen.getByRole("region", { name: "Example records table viewport" });
    const table = screen.getByRole("table", { name: "Example records" });
    const header = screen.getByRole("columnheader", { name: "Name" });
    const row = screen.getByRole("cell", { name: "First record" });
    expect(region).toContainElement(table);
    expect(table.querySelector("thead")?.nextElementSibling).toBe(table.querySelector("tbody"));
    expect(header.compareDocumentPosition(row) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(region).toHaveClass("overflow-x-auto");
    expect(header).not.toHaveClass("top-16");
  });

  it("keeps pagination after and outside the scrollable table viewport", () => {
    render(
      <>
        <Table label="Records"><thead><tr><Th>Record</Th></tr></thead><tbody><tr><Td>A</Td></tr></tbody></Table>
        <Pagination page={1} pageSize={10} total={24} onPage={vi.fn()} />
      </>,
    );
    const viewport = screen.getByRole("region", { name: "Records table viewport" });
    const pagination = screen.getByRole("navigation", { name: "Pagination" });
    expect(viewport.parentElement).toBe(pagination.parentElement);
    expect(viewport.compareDocumentPosition(pagination) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("preserves sort order selection and stable pagination controls", () => {
    const rows = [
      { version: 14, createdAt: "2026-11-06T04:00:00Z" },
      { version: 15, createdAt: "2026-11-06T05:00:00Z" },
    ];
    expect(sortModelHistory(rows, "newest").map((row) => row.version)).toEqual([15, 14]);
    expect(sortModelHistory(rows, "oldest").map((row) => row.version)).toEqual([14, 15]);

    const onPage = vi.fn();
    render(<Pagination page={2} pageSize={10} total={24} onPage={onPage} />);
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(onPage).toHaveBeenCalledWith(3);
    expect(screen.getByText("Page 2 of 3")).toBeInTheDocument();
  });
});
