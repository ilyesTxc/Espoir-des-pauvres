import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";
import { item, itemDetail, lookups, page, status } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { failure, server, url } from "../../test/server";

const redistribution = {
  id: 5,
  label: "D-2026-001",
  date: "2026-03-02",
  destination: status("DIRECT_GIFT", "Direct gift", "neutral"),
  item: { reference: "REF-0001", description: "oak table", status: status("RESERVED", "Reserved", "warning") },
  status: status("AWAITING_CONFIRMATION", "Awaiting confirmation", "warning"),
};
const sheet = {
  ...redistribution,
  facts: [{ label: "Request date", value: "2026-03-01", type: "date" }],
  confirmations: [],
  waiting: true,
  expires_at: "2026-03-09T10:00:00+01:00",
  at_shop: false,
  pdf_url: "/api/redistributions/5/pdf/",
};

beforeEach(() =>
  server.use(
    http.get(url("lookups/"), () => HttpResponse.json(lookups)),
    http.get(url("items/REF-0001/"), () => HttpResponse.json(itemDetail)),
    http.get(url("redistributions/5/"), () => HttpResponse.json(sheet)),
  ),
);

describe("redistributions", () => {
  it("lists them", async () => {
    server.use(http.get(url("redistributions/"), () => HttpResponse.json(page([redistribution]))));
    renderApp("/app/redistributions");
    expect(await screen.findByRole("link", { name: "D-2026-001" })).toHaveAttribute("href", "/app/redistributions/5");
    expect(screen.getByText("Awaiting confirmation")).toHaveClass("badge-warning");
  });

  it("records a direct gift chosen among four destinations and opens its sheet", async () => {
    let sent: unknown;
    server.use(
      http.post(url(`items/${item.reference}/redistributions/`), async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json({ id: 5, message: "Redistribution saved: the item is reserved." }, { status: 201 });
      }),
    );
    const { user } = renderApp("/app/redistributions/new/REF-0001");
    expect(await screen.findAllByRole("radio")).toHaveLength(4);
    await user.click(screen.getByRole("radio", { name: /Direct gift/ }));
    await user.selectOptions(screen.getByLabelText("Requester"), "7");
    await user.selectOptions(screen.getByLabelText("Beneficiary"), "6");
    await user.click(screen.getByLabelText("Ali Carrier"));
    await user.click(screen.getByRole("button", { name: "Save the redistribution" }));
    expect(await screen.findByRole("heading", { name: "D-2026-001" })).toBeInTheDocument();
    expect(sent).toMatchObject({ destination: "DIRECT_GIFT", requester: "7", beneficiary: "6", carriers: [3] });
    expect(screen.getByText("01/03/2026")).toBeInTheDocument();
  });

  it("shows the errors of the chosen destination", async () => {
    server.use(http.post(url("items/REF-0001/redistributions/"), () => failure(400, "Please correct the errors below.", { collector: ["The collector is required."] })));
    const { user } = renderApp("/app/redistributions/new/REF-0001");
    await user.click(await screen.findByRole("radio", { name: /Garde-meuble/ }));
    await user.click(screen.getByRole("button", { name: "Save the redistribution" }));
    await waitFor(() => expect(screen.getByLabelText("Collector")).toHaveAccessibleDescription("The collector is required."));
  });

  it("refuses an item that left the stock", async () => {
    server.use(http.get(url("items/REF-0001/"), () => HttpResponse.json({ ...itemDetail, can_redistribute: false })));
    renderApp("/app/redistributions/new/REF-0001");
    expect(await screen.findByRole("alert")).toHaveTextContent("This item is no longer in stock");
  });
});
