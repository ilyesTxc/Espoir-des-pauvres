import { act, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { offer, status } from "../test/fixtures";
import { renderApp } from "../test/render";
import { me, server, url } from "../test/server";
import { POLL_MS } from "./usePoll";

const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
const visibility = (value: DocumentVisibilityState) => vi.spyOn(document, "visibilityState", "get").mockReturnValue(value);

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }));
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

const donor = (value: string, label: string) => ({
  id: 1, round: 1, party: "Donor", name: "Leila", status: status(value, label, "info"),
  sent_at: null, answered_at: null, expires_at: null, reason: "",
});

describe("live updates", () => {
  it("reads the notification count every 30 s as a background read, and not while hidden", async () => {
    const asked: (string | null)[] = [];
    let unread = 2;
    server.use(
      http.get(url("me/"), ({ request }) => {
        asked.push(request.headers.get("X-Background"));
        return HttpResponse.json({ ...me, unread });
      }),
    );
    renderApp("/app/help");
    await screen.findByRole("link", { name: "Notifications: 2 unread" });
    unread = 3;
    await wait(POLL_MS);
    expect(await screen.findByRole("link", { name: "Notifications: 3 unread" })).toBeInTheDocument();
    expect(asked).toEqual([null, "1"]);
    visibility("hidden");
    await wait(POLL_MS * 3);
    expect(asked).toHaveLength(2);
    visibility("visible");
    await wait(POLL_MS);
    await waitFor(() => expect(asked).toHaveLength(3));
  });

  it("shows a confirmation that arrives while the offer is open", async () => {
    let answered = false;
    server.use(
      http.get(url("offers/O-2026-001/"), () =>
        HttpResponse.json({
          ...offer,
          status: answered ? status("CONFIRMED", "Confirmed", "success") : status("AWAITING_CONFIRMATION", "Awaiting confirmation", "warning"),
          confirmations: [answered ? donor("CONFIRMED", "Confirmed by them") : donor("PENDING", "Pending")],
        }),
      ),
      http.get(url("lookups/"), () => HttpResponse.json({ categories: [], places: [], carriers: [], vehicles: [] })),
    );
    renderApp("/app/offers/O-2026-001");
    await screen.findByText("Awaiting confirmation");
    expect(screen.queryByText("The donor confirmed")).not.toBeInTheDocument();
    answered = true;
    await wait(POLL_MS);
    expect(await screen.findByText("The donor confirmed")).toBeInTheDocument();
    expect(screen.getByText("Confirmed")).toHaveClass("badge-flash");
  });
});
