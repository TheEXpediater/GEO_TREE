import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { OverflowMenu } from "@/components/ui/Navigation";

describe("floating overflow menu", () => {
  it("portals outside overflow ancestors and closes with Escape to its trigger", () => {
    render(
      <div className="overflow-hidden">
        <OverflowMenu label="Actions for admin" items={[{ label: "Edit", onSelect: () => {} }]} />
      </div>,
    );

    const trigger = screen.getByRole("button", { name: "Actions for admin" });
    fireEvent.click(trigger);
    const menu = screen.getByRole("menu");
    expect(menu.parentElement).toBe(document.body);
    expect(screen.getByRole("menuitem", { name: "Edit" })).toHaveFocus();

    fireEvent.keyDown(screen.getByRole("menuitem", { name: "Edit" }), { key: "Escape" });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });
});
