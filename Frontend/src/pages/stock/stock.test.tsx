import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";
import { item, itemDetail, lookups, page, status } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { failure, server, url } from "../../test/server";

beforeEach(() => server.use(http.get(url("lookups/"), () => HttpResponse.json(lookups))));

describe("stock", () => {
  it("shows the items of the page by place, and links the other places to their page", async () => {
    const place = (id: number, name: string, shown: boolean) => ({
      id, name, kind: "Garde-meuble", count: 1, first_page: shown ? 1 : 2, shown, items: shown ? [item] : [], pdf_url: `/api/stock/places/${id}/pdf/`,
    });
    server.use(http.get(url("stock/"), () => HttpResponse.json({ page: 1, pages: 2, count: 51, page_size: 50, places: [place(2, "Tunis", true), place(3, "Sfax", false)] })));
    renderApp("/app/stock");
    const table = await screen.findByRole("table", { name: "Items at Tunis" });
    expect(within(table).getByRole("link", { name: "REF-0001" })).toHaveAttribute("href", "/app/stock/items/REF-0001");
    expect(screen.getByRole("link", { name: "Show its items (page 2)" })).toHaveAttribute("href", "/app/stock?page=2");
    expect(screen.getByRole("link", { name: "Print Sfax (PDF)" })).toHaveAttribute("href", "/api/stock/places/3/pdf/");
  });
});

describe("item sheet", () => {
  it("shows the history as a timeline and changes the place", async () => {
    let sent: unknown;
    server.use(
      http.get(url("items/REF-0001/"), () => HttpResponse.json(itemDetail)),
      http.post(url("items/REF-0001/place/"), async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json({ ...itemDetail, message: "Place changed (written in the history)." });
      }),
    );
    const { user } = renderApp("/app/stock/items/REF-0001");
    expect(await screen.findByText("Change of place", { selector: "li p" })).toBeInTheDocument();
    expect(screen.getByText("05/03/2026 10:30")).toBeInTheDocument();
    await screen.findByRole("option", { name: "Garde-meuble Tunis" });
    await user.selectOptions(screen.getByLabelText("New place"), "2");
    await user.click(screen.getByRole("button", { name: "Change the place" }));
    await waitFor(() => expect(sent).toEqual({ location: "2" }));
  });

  it("offers the return only from a dépôt-vente and shows a refusal", async () => {
    server.use(
      http.get(url("items/REF-0001/"), () => HttpResponse.json({ ...itemDetail, can_move: false, can_redistribute: false, can_take_back: true })),
      http.post(url("items/REF-0001/take-back/"), () => failure(409, "Item REF-0001 is LEFT: this is not possible now.")),
    );
    const { user } = renderApp("/app/stock/items/REF-0001");
    await user.click(await screen.findByRole("button", { name: "Take the item back" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("this is not possible now");
    expect(screen.queryByRole("link", { name: "Redistribute" })).not.toBeInTheDocument();
  });
});

describe("search", () => {
  it("searches by category, keywords and property", async () => {
    let asked = new URLSearchParams();
    server.use(
      http.get(url("search/"), ({ request }) => {
        asked = new URL(request.url).searchParams;
        return HttpResponse.json(page([item]));
      }),
    );
    const { user } = renderApp("/app/search");
    await screen.findByRole("option", { name: "Furniture" });
    await user.selectOptions(screen.getByLabelText("Category"), "1");
    await user.type(screen.getByLabelText("Property"), "width");
    await user.selectOptions(screen.getByLabelText("Operator"), ">");
    await user.type(screen.getByLabelText("Value"), "1");
    await user.click(screen.getByRole("button", { name: "Search" }));
    const table = await screen.findByRole("table", { name: "Items found" });
    expect(within(table).getByText("Garde-meuble Tunis")).toBeInTheDocument();
    expect(Object.fromEntries(asked)).toMatchObject({ category: "1", "p-TOTAL_FORMS": "1", "p-0-name": "width", "p-0-operator": ">", "p-0-value": "1" });
  });

  it("says when nothing matches and shows a refused criterion", async () => {
    server.use(http.get(url("search/"), () => failure(400, 'The operator ">" needs a number.')));
    const { user } = renderApp("/app/search");
    await user.click(await screen.findByRole("button", { name: "Search" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("needs a number");
  });
});

describe("instant search", () => {
  const results = () => page([item]);

  it("searches 300 ms after the typing stops, once", async () => {
    const asked: string[] = [];
    server.use(
      http.get(url("search/"), ({ request }) => {
        asked.push(new URL(request.url).searchParams.get("keywords") ?? "");
        return HttpResponse.json(results());
      }),
    );
    const { user } = renderApp("/app/search");
    await user.type(await screen.findByLabelText("Keywords"), "oak");
    expect(asked).toEqual([]);
    expect(await screen.findByRole("table", { name: "Items found" })).toBeInTheDocument();
    expect(asked).toEqual(["oak"]);
    expect(screen.getByTestId("address").textContent).toContain("keywords=oak");
  });

  it("shows the filters of the address as chips, removed one by one", async () => {
    server.use(http.get(url("search/"), () => HttpResponse.json(results())));
    const { user } = renderApp("/app/search?category=1&place=5&status=RESERVED&p-TOTAL_FORMS=0&p-INITIAL_FORMS=0");
    await user.click(await screen.findByRole("button", { name: "Remove the filter Place: Dépôt-vente Carthage" }));
    const address = () => screen.getByTestId("address").textContent;
    expect(address()).not.toContain("place=");
    expect(address()).toContain("status=RESERVED");
    expect(screen.getByRole("button", { name: "Remove the filter Status: Reserved" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Remove the filter Category: Furniture" }));
    expect(address()).toContain("category=&");
  });
});

describe("item history", () => {
  it("is a timeline with the confirmation inside its entry", async () => {
    const answer = { id: 3, round: 1, party: "Beneficiary", name: "Sana", status: status("CONFIRMED", "Confirmed", "success"), sent_at: null, answered_at: "2026-03-06T09:00:00+01:00", expires_at: null, reason: "" };
    const history = [...itemDetail.history, { id: 2, date_time: "2026-03-06T09:00:00+01:00", kind: "CONFIRMATION", type: "Confirmation", description: "Confirmed", by: null, confirmation: answer }];
    server.use(http.get(url("items/REF-0001/"), () => HttpResponse.json({ ...itemDetail, history })));
    renderApp("/app/stock/items/REF-0001");
    const box = await screen.findByRole("group", { name: "Confirmation" });
    expect(box).toHaveTextContent("Beneficiary: Sana");
    expect(box).toHaveTextContent("06/03/2026 09:00");
    expect(box.closest("li")?.querySelector("svg")).not.toBeNull();
    expect(screen.getByText("Change of place", { selector: "p" }).closest("ol")?.children).toHaveLength(2);
  });
});
