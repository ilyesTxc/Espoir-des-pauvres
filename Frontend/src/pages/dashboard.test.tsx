import { act, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";
import { POLL_MS } from "../api/usePoll";
import { renderApp } from "../test/render";
import { server, url } from "../test/server";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("dashboard", () => {
  it("links each card to the list it counts", async () => {
    renderApp("/app/dashboard");
    expect(await screen.findByRole("link", { name: /1\s*Waiting for confirmation/ })).toHaveAttribute(
      "href",
      "/app/redistributions?status=AWAITING_CONFIRMATION",
    );
  });

  it("shows the months, with the values on keyboard focus and as a table", async () => {
    renderApp("/app/dashboard");
    const january = await screen.findByRole("img", { name: "January: 4 offers received, 2 items redistributed" });
    act(() => january.focus());
    expect(screen.getByText("January: 4 offers received, 2 items redistributed")).toBeVisible();
    expect(within(screen.getByRole("table")).getByRole("row", { name: "January 4 2" })).toBeInTheDocument();
  });

  it("takes a changed count, at once when motion is reduced", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.stubGlobal("matchMedia", () => ({ matches: true }));
    let stock = 120;
    server.use(http.get(url("dashboard/"), () => HttpResponse.json({ offers: 3, redistributions: 1, stock, unread: 2 })));
    renderApp("/app/dashboard");
    await screen.findByRole("link", { name: /120\s*Items in stock/ });
    stock = 500;
    await act(() => vi.advanceTimersByTimeAsync(POLL_MS + 50));
    expect(await screen.findByRole("link", { name: /500\s*Items in stock/ })).toBeInTheDocument();
  });
});
