import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { page } from "../test/fixtures";
import { renderApp } from "../test/render";
import { failure, me, server, url } from "../test/server";

const asAdmin = () => http.get(url("me/"), () => HttpResponse.json({ ...me, is_admin: true }));
const address = () => screen.getByTestId("address").textContent;

/** Records what the page sends to `path` and answers `answer`. */
function capture(method: "post" | "put" | "delete", path: string, answer: object = {}) {
  const sent: unknown[] = [];
  server.use(
    http[method](url(path), async ({ request }) => {
      sent.push(await request.json().catch(() => null));
      return HttpResponse.json(answer);
    }),
  );
  return sent;
}

describe("statistics", () => {
  it("shows the tables and bars of a year and the parts to print", async () => {
    server.use(
      http.get(url("statistics/years/"), () => HttpResponse.json({ years: [2026, 2025], parts: [{ key: "offers", title: "Offers" }] })),
      http.get(url("statistics/"), () =>
        HttpResponse.json({ year: 2026, sections: [{ key: "offers", title: "Offers received", headers: ["Outcome", "Offers"], rows: [["Received", 7]], bars: [{ label: "Received", value: 7 }] }] }),
      ),
    );
    const { user } = renderApp("/app/statistics");
    const table = await screen.findByRole("table", { name: "Offers received" });
    expect(within(table).getByRole("cell", { name: "7" })).toHaveClass("text-right");
    expect(screen.getByRole("link", { name: "Print the chosen parts (PDF)" })).toHaveAttribute("href", "/api/statistics/pdf/?year=2026&sent=1&parts=offers");
    await user.click(screen.getByLabelText("Offers"));
    expect(screen.getByText("Choose at least one part to print.")).toBeInTheDocument();
  });
});

describe("statistics drill-down", () => {
  it("opens the list behind a bar, by click or keyboard, and closes it", async () => {
    let asked = "";
    server.use(
      http.get(url("statistics/years/"), () => HttpResponse.json({ years: [2026], parts: [] })),
      http.get(url("statistics/"), () =>
        HttpResponse.json({ year: 2026, sections: [{ key: "offers", title: "Offers received", headers: ["Outcome", "Offers"], rows: [["Received", 1]], bars: [{ label: "Received", value: 1 }], clickable: true }] }),
      ),
      http.get(url("statistics/details/"), ({ request }) => {
        asked = new URL(request.url).search;
        return HttpResponse.json(page([{ title: "O-2026-001", detail: "Leila", link: "/app/offers/O-2026-001" }], { title: "Received (2026)" }));
      }),
    );
    const { user } = renderApp("/app/statistics");
    const bar = await screen.findByRole("button", { name: "Received: 1. Show the list" });
    await user.hover(bar);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Received: 1");
    bar.focus();
    await user.keyboard("{Enter}");
    expect(await screen.findByRole("link", { name: "O-2026-001" })).toHaveAttribute("href", "/app/offers/O-2026-001");
    expect(asked).toBe("?year=2026&section=offers&row=0&page=1");
    await user.click(screen.getByRole("button", { name: "Close the list" }));
    expect(screen.queryByRole("link", { name: "O-2026-001" })).not.toBeInTheDocument();
  });
});

describe("notifications", () => {
  it("shows the links to pass on and marks notices as read", async () => {
    const notice = { id: 4, title: "A refusal", message: "The donor refused.", link: "", created_at: "2026-03-02T10:00:00+01:00", read: false };
    server.use(
      http.get(url("notifications/"), () =>
        HttpResponse.json(page([notice], { unread: 1, pending: [{ ...notice, id: 8, link: "http://x/confirm/abc", party: "Leila", expires_at: "2026-03-09T10:00:00+01:00" }] })),
      ),
    );
    const one = capture("post", "notifications/4/read/");
    const all = capture("post", "notifications/read/");
    const { user } = renderApp("/app/notifications");
    expect(await screen.findByText("http://x/confirm/abc")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mark as read: A refusal" }));
    await user.click(screen.getByRole("button", { name: "Mark all as read" }));
    await waitFor(() => expect([one.length, all.length]).toEqual([1, 1]));
  });
});

describe("administration", () => {
  const account = { id: 2, username: "amal", full_name: "Amal", phone: "", email: "", is_admin: false, is_active: true, last_login: null };

  it("is refused to a member", async () => {
    renderApp("/app/administration");
    expect(await screen.findByRole("heading", { name: "Access refused" })).toBeInTheDocument();
  });

  it("creates an account, and asks before deactivating one", async () => {
    server.use(asAdmin(), http.get(url("administration/accounts/"), () => HttpResponse.json(page([account]))));
    const created = capture("post", "administration/accounts/", { message: 'Account "nour" created.' });
    const left = capture("post", "administration/accounts/2/deactivate/");
    const { user } = renderApp("/app/administration");
    await user.type(await screen.findByLabelText("Username"), "nour");
    await user.click(screen.getByRole("button", { name: "Create the account" }));
    expect(await screen.findByText('Account "nour" created.')).toBeInTheDocument();
    expect(created).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Deactivate amal" }));
    expect(left).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Deactivate the account" }));
    await waitFor(() => expect(left).toHaveLength(1));
  });

  it("draws the form of a reference list from the server and deletes after a confirmation", async () => {
    const fields = [{ name: "name", label: "Name", required: true, type: "text", choices: [] }];
    server.use(
      asAdmin(),
      http.get(url("administration/reference/"), () => HttpResponse.json({ kinds: [{ key: "carriers", title: "Carriers", singular: "carrier" }] })),
      http.get(url("administration/reference/carriers/"), () =>
        HttpResponse.json(page([{ id: 3, label: "Ali", values: { name: "Ali" } }], { title: "Carriers", singular: "carrier", fields })),
      ),
      http.delete(url("administration/reference/carriers/3/"), () => failure(409, "This carrier is used and cannot be deleted.")),
    );
    const created = capture("post", "administration/reference/carriers/");
    const { user } = renderApp("/app/administration/reference/carriers");
    await user.type(await screen.findByLabelText(/^Name/), "Nabil");
    await user.click(screen.getByRole("button", { name: "Create" }));
    await waitFor(() => expect(created).toEqual([{ name: "Nabil" }]));
    await user.click(screen.getByRole("button", { name: "Delete Ali" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Delete" }));
    expect(await screen.findByText("This carrier is used and cannot be deleted.")).toBeInTheDocument();
  });

  it("restores a backup only with the confirmation box", async () => {
    server.use(asAdmin(), http.get(url("administration/backups/"), () => HttpResponse.json(page([{ id: 1, created_at: "2026-03-02T10:00:00+01:00", kind: "Manual" }]))));
    const sent = capture("post", "administration/backups/1/restore/");
    const { user } = renderApp("/app/administration/backups");
    await user.click(await screen.findByRole("button", { name: "Restore the backup of 02/03/2026 10:00" }));
    await user.click(screen.getByLabelText(/^I confirm/));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Restore" }));
    await waitFor(() => expect(sent).toEqual([{ id: 1, confirm: true }]));
  });

  it("prints the annual report of a year", async () => {
    server.use(asAdmin(), http.get(url("statistics/years/"), () => HttpResponse.json({ years: [2026], parts: [] })));
    renderApp("/app/administration/annual-report");
    expect(await screen.findByRole("link", { name: "Print the annual report (PDF)" })).toHaveAttribute("href", "/api/administration/annual-report/?year=2026");
  });
});

describe("public confirmation", () => {
  const summary = {
    step: "answer",
    order: "O-2026-001",
    party_name: "Leila",
    party: "Donor",
    expires_at: "2026-03-09T10:00:00+01:00",
    rows: [{ label: "Date of the offer", value: "2026-03-02", type: "date" }],
    lines: [{ nature: "chair", quantity: 4, description: "" }],
  };
  const anonymous = () => http.get(url("me/"), () => failure(401, "You are not logged in."));

  it("confirms without logging in", async () => {
    server.use(anonymous(), http.get(url("confirmations/abc/"), () => HttpResponse.json(summary)));
    const sent = capture("post", "confirmations/abc/confirm/", { outcome: "confirm", message: "Your confirmation has been recorded." });
    const { user } = renderApp("/confirm/abc");
    await user.click(await screen.findByRole("button", { name: "Confirm" }));
    expect(await screen.findByRole("heading", { name: "Thank you" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Confirmed" })).toHaveClass("result-mark");
    // On the page, and announced by the toast.
    expect(screen.getAllByText("Your confirmation has been recorded.")).toHaveLength(2);
    expect(sent).toHaveLength(1);
    expect(address()).toBe("/confirm/abc");
  });

  it("refuses with a reason, after a confirmation", async () => {
    server.use(anonymous(), http.get(url("confirmations/abc/"), () => HttpResponse.json(summary)));
    const sent = capture("post", "confirmations/abc/refuse/", { outcome: "refuse", message: "Your refusal has been recorded." });
    const { user } = renderApp("/confirm/abc");
    await user.click(await screen.findByRole("button", { name: "Refuse" }));
    await user.type(screen.getByLabelText("Reason for refusal"), "Too late");
    await user.click(screen.getByRole("button", { name: "Send my refusal" }));
    expect(sent).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Yes, refuse" }));
    await waitFor(() => expect(sent).toEqual([{ reason: "Too late" }]));
    expect(await screen.findByRole("img", { name: "Refused" })).toHaveClass("result-mark");
  });

  it.each([
    [404, "Unknown link.", "Link not found"],
    [410, "This link has expired", "This link cannot be used"],
    [409, "This request was already answered.", "This link cannot be used"],
  ])("explains a link that cannot be used (%s)", async (code, message, title) => {
    server.use(anonymous(), http.get(url("confirmations/abc/"), () => failure(code, message)));
    renderApp("/confirm/abc");
    expect(await screen.findByRole("heading", { name: title })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(message);
  });
});
