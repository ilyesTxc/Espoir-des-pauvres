import { fireEvent, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { renderApp } from "../../test/render";
import { server, url } from "../../test/server";

const address = () => screen.getByTestId("address").textContent;
const ready = () => screen.findByRole("heading", { name: "Help" });

describe("command palette", () => {
  it("opens with Ctrl+K and goes to a page with the keyboard", async () => {
    const { user } = renderApp("/app/help");
    await ready();
    await user.keyboard("{Control>}k{/Control}");
    const box = screen.getByRole("combobox", { name: "Page or reference" });
    await user.type(box, "st");
    const options = within(screen.getByRole("listbox")).getAllByRole("option");
    expect(options.map((o) => o.textContent)).toEqual(["Stock", "Statistics", "Redistributions"]);
    expect(options[0]).toHaveAttribute("aria-selected", "true");
    server.use(http.get(url("statistics/years/"), () => HttpResponse.json({ years: [2026], parts: [] })));
    server.use(http.get(url("statistics/"), () => HttpResponse.json({ year: 2026, sections: [] })));
    await user.keyboard("{ArrowDown}{Enter}");
    expect(address()).toBe("/app/statistics");
    expect(screen.queryByRole("combobox", { name: "Page or reference" })).not.toBeInTheDocument();
  });

  it("opens an item or an offer by its reference, also with Cmd+K", async () => {
    server.use(http.get(url("offers/O-2026-007/"), () => HttpResponse.json({ error: "Unknown offer.", fields: {} }, { status: 404 })));
    const { user } = renderApp("/app/help");
    await ready();
    fireEvent.keyDown(window, { key: "k", metaKey: true });
    await user.type(screen.getByRole("combobox"), "12");
    expect(screen.getByRole("option", { name: "Open item REF-0012" })).toBeInTheDocument();
    await user.clear(screen.getByRole("combobox"));
    await user.type(screen.getByRole("combobox"), "o-2026-007{Enter}");
    expect(address()).toBe("/app/offers/O-2026-007");
  });

  it("lists the shortcuts with ?, but not while typing", async () => {
    const { user } = renderApp("/app/password");
    await user.type(await screen.findByLabelText(/Current password/i), "?");
    expect(screen.queryByRole("heading", { name: "Keyboard shortcuts" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("heading", { level: 1 }));
    await user.keyboard("?");
    expect(screen.getByRole("heading", { name: "Keyboard shortcuts" })).toBeInTheDocument();
  });
});
