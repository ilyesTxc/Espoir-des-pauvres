import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { page } from "../test/fixtures";
import { renderApp } from "../test/render";
import { failure, server, url } from "../test/server";

const notice = { id: 4, title: "A refusal", message: "The donor refused.", link: "", created_at: "2026-03-02T10:00:00+01:00", read: false };
const panel = () => HttpResponse.json(page([notice], { unread: 1, pending: [] }));

/** A server answer held until the test releases it. */
function held() {
  let release!: () => void;
  const wait = new Promise<void>((resolve) => (release = resolve));
  return { wait, release };
}

describe("marking as read", () => {
  it.each([
    ["Mark as read: A refusal", "notifications/4/read/"],
    ["Mark all as read", "notifications/read/"],
  ])("%s is shown before the server answers, and undone if it refuses", async (button, path) => {
    const answer = held();
    server.use(
      http.get(url("notifications/"), panel),
      http.post(url(path), async () => {
        await answer.wait;
        return failure(500, "Something went wrong on the server.");
      }),
    );
    const { user } = renderApp("/app/notifications");
    await user.click(await screen.findByRole("button", { name: button }));
    await waitFor(() => expect(screen.queryByText("Unread")).not.toBeInTheDocument());
    answer.release();
    expect(await screen.findByText("Not marked as read: Something went wrong on the server.")).toBeInTheDocument();
    expect(screen.getByText("Unread")).toBeInTheDocument();
  });
});
