import { act, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";
import { POLL_MS } from "../../api/usePoll";
import { renderApp } from "../../test/render";
import { server, url } from "../../test/server";
import { RETRY_MS } from "./OfflineBanner";

afterEach(() => vi.useRealTimers());

describe("offline banner", () => {
  it("appears when the server cannot be reached and goes when it comes back", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let down = true;
    renderApp("/app/dashboard");
    await screen.findByRole("link", { name: /120\s*Items in stock/ });
    // The whole server goes down: every address fails; when it is back, the others answer.
    server.use(http.all("*/api/*", () => (down ? HttpResponse.error() : undefined)));
    await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
    expect(await screen.findByText(/You are offline/)).toBeInTheDocument();
    // Still down: the banner stays.
    await act(() => vi.advanceTimersByTimeAsync(RETRY_MS));
    expect(screen.getByText(/You are offline/)).toBeInTheDocument();
    down = false;
    await act(() => vi.advanceTimersByTimeAsync(RETRY_MS));
    await waitFor(() => expect(screen.queryByText(/You are offline/)).not.toBeInTheDocument());
  });

  it("follows the browser when the network is cut", async () => {
    renderApp("/app/help");
    await screen.findByRole("heading", { name: "Help" });
    act(() => void window.dispatchEvent(new Event("offline")));
    expect(screen.getByText(/You are offline/)).toBeInTheDocument();
  });
});
