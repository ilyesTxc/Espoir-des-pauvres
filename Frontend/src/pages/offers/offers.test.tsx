import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";
import { lookups, offer, page, status } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { failure, server, url } from "../../test/server";

const address = () => screen.getByTestId("address").textContent;
const sent: { body?: unknown; key?: string | null; count: number } = { count: 0 };

async function record(request: Request) {
  sent.count += 1;
  sent.key = request.headers.get("X-Submission-Key");
  sent.body = await request.json();
}

beforeEach(() => {
  sent.count = 0;
  server.use(
    http.get(url("lookups/"), () => HttpResponse.json(lookups)),
    http.get(url("offers/O-2026-001/"), () => HttpResponse.json(offer)),
  );
});

describe("offers list", () => {
  const rows = [{ reference: "O-2026-001", reception_date: "2026-03-02", donor: "Leila", status: offer.status }];
  const filters = [
    { value: "to-process", label: "Offers to process" },
    { value: "REFUSED", label: "Refused" },
  ];

  it("shows the offers, filters, searches and changes page", async () => {
    const asked: string[] = [];
    server.use(
      http.get(url("offers/"), ({ request }) => {
        asked.push(new URL(request.url).search);
        return HttpResponse.json(page(rows, { pages: 2, count: 60, filter: "to-process", filters }));
      }),
    );
    const { user } = renderApp("/app/offers");
    const table = await screen.findByRole("table", { name: "Offers" });
    expect(within(table).getByRole("link", { name: "O-2026-001" })).toHaveAttribute("href", "/app/offers/O-2026-001");
    expect(within(table).getByText("02/03/2026")).toBeInTheDocument();
    expect(within(table).getByText("In progress")).toHaveClass("badge-info");
    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(asked).toContain("?page=2"));
    await user.selectOptions(screen.getByLabelText("Show"), "REFUSED");
    await waitFor(() => expect(asked).toContain("?status=REFUSED"));
    await user.type(screen.getByLabelText("Reference or donor"), "lei{Enter}");
    await waitFor(() => expect(asked).toContain("?status=REFUSED&q=lei"));
  });

  it("has an empty state", async () => {
    server.use(http.get(url("offers/"), () => HttpResponse.json(page([], { filter: "to-process", filters }))));
    renderApp("/app/offers");
    expect(await screen.findByText(/No offer to process/)).toBeInTheDocument();
  });
});

describe("new offer", () => {
  it("sends the filled lines only and opens the offer", async () => {
    server.use(
      http.post(url("offers/"), async ({ request }) => {
        await record(request);
        return HttpResponse.json({ reference: "O-2026-001", message: "Offer O-2026-001 saved (in progress)." }, { status: 201 });
      }),
    );
    const { user } = renderApp("/app/offers/new");
    await user.type(await screen.findByLabelText("Donor's name"), "Leila");
    await user.selectOptions(screen.getByLabelText("Category"), "1");
    await user.type(screen.getByLabelText("Nature"), "chair");
    await user.click(screen.getByRole("button", { name: "Add a line" }));
    await user.dblClick(screen.getByRole("button", { name: "Save the offer" }));
    expect(await screen.findByRole("heading", { name: "Offer O-2026-001" })).toBeInTheDocument();
    expect(address()).toBe("/app/offers/O-2026-001");
    expect(sent.count).toBe(1); // a double click records one offer
    expect(sent.key).toMatch(/^[0-9a-f]{32}$/);
    expect((sent.body as { lines: unknown[] }).lines).toHaveLength(1);
    expect(screen.getByText("Offer O-2026-001 saved (in progress).").closest("[aria-live]")).not.toBeNull();
  });

  it("shows the errors of the server under their fields", async () => {
    server.use(
      http.post(url("offers/"), () =>
        failure(400, "Please correct the errors below.", { "donor.name": ["The donor's name is required."], "lines.0.quantity": ["Enter a whole number."] }),
      ),
    );
    const { user } = renderApp("/app/offers/new");
    await user.type(await screen.findByLabelText("Nature"), "chair");
    await user.click(screen.getByRole("button", { name: "Save the offer" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Please correct the errors below.");
    expect(screen.getByLabelText("Donor's name")).toHaveAccessibleDescription("The donor's name is required.");
    expect(screen.getByLabelText("Quantity")).toHaveAttribute("aria-invalid", "true");
  });
});

describe("offer sheet", () => {
  it("accepts the offer with its details", async () => {
    server.use(
      http.post(url("offers/O-2026-001/decision/"), async ({ request }) => {
        await record(request);
        return HttpResponse.json({ ...offer, message: "Offer accepted." });
      }),
    );
    const { user } = renderApp("/app/offers/O-2026-001");
    await user.click(await screen.findByRole("radio", { name: "Yes" }));
    await user.selectOptions(screen.getByLabelText("Planned storage place"), "2");
    await user.click(screen.getByLabelText("Ali Carrier"));
    await user.click(screen.getByRole("button", { name: "Save the decision" }));
    await waitFor(() => expect(sent.body).toMatchObject({ decision: "ACCEPT", planned_location: "2", carriers: [3] }));
  });

  it("asks before refusing", async () => {
    server.use(
      http.post(url("offers/O-2026-001/decision/"), async ({ request }) => {
        await record(request);
        return HttpResponse.json({ ...offer, message: "Offer refused." });
      }),
    );
    const { user } = renderApp("/app/offers/O-2026-001");
    await user.click(await screen.findByRole("radio", { name: "No" }));
    await user.click(screen.getByRole("button", { name: "Save the decision" }));
    expect(sent.count).toBe(0);
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Refuse the offer" }));
    await waitFor(() => expect(sent.body).toMatchObject({ decision: "REFUSE" }));
  });

  it("asks before deleting a line and shows why it cannot be deleted", async () => {
    server.use(http.delete(url("offers/O-2026-001/lines/9/"), () => failure(400, "An offer keeps at least one line.")));
    const { user } = renderApp("/app/offers/O-2026-001");
    await user.click(await screen.findByRole("button", { name: "Delete the line chair" }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Delete the line" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("at least one line");
  });

  it("offers no action the server does not allow", async () => {
    const done = { ...offer, status: status("REFUSED", "Refused", "danger"), can_decide: false, can_correct: false };
    server.use(http.get(url("offers/O-2026-001/"), () => HttpResponse.json(done)));
    renderApp("/app/offers/O-2026-001");
    await screen.findByRole("heading", { name: "Offer O-2026-001" });
    expect(screen.queryByRole("button", { name: /Save the decision|Add a line|Delete/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Edit the offer" })).not.toBeInTheDocument();
  });

  it("corrects the offer", async () => {
    server.use(
      http.put(url("offers/O-2026-001/"), async ({ request }) => {
        await record(request);
        return HttpResponse.json({ ...offer, message: "Offer O-2026-001 corrected." });
      }),
    );
    const { user } = renderApp("/app/offers/O-2026-001/edit");
    const name = await screen.findByLabelText("Donor's name");
    await user.clear(name);
    await user.type(name, "Leila T.");
    await user.click(screen.getByRole("button", { name: "Save the changes" }));
    await waitFor(() => expect(address()).toBe("/app/offers/O-2026-001"));
    expect(sent.body).toMatchObject({ name: "Leila T.", reception_date: "2026-03-02" });
  });

  it("shows the not found page", async () => {
    server.use(http.get(url("offers/O-1/"), () => failure(404, "Unknown offer.")));
    renderApp("/app/offers/O-1");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });
});

describe("correction of a record changed by someone else", () => {
  const message = "This record was changed by someone else. Reload it.";

  it("sends the version read and offers to reload after the refusal", async () => {
    server.use(
      http.put(url("offers/O-2026-001/"), async ({ request }) => {
        await record(request);
        return failure(409, message);
      }),
    );
    const { user } = renderApp("/app/offers/O-2026-001/edit");
    await user.click(await screen.findByRole("button", { name: "Save the changes" }));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(sent.body).toMatchObject({ version: 1 });
    expect(screen.getByRole("button", { name: "Reload" })).toBeInTheDocument();
  });

  it("does the same for a line", async () => {
    server.use(
      http.put(url("offers/O-2026-001/lines/9/"), async ({ request }) => {
        await record(request);
        return failure(409, message);
      }),
    );
    const { user } = renderApp("/app/offers/O-2026-001");
    await user.click(await screen.findByRole("button", { name: "Edit the line chair" }));
    await user.click(screen.getByRole("button", { name: "Save the line" }));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(sent.body).toMatchObject({ version: 1 });
    expect(screen.getByRole("button", { name: "Reload" })).toBeInTheDocument();
  });
});
