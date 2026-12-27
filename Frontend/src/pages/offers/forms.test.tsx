import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { lookups, offer } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { failure, server, url } from "../../test/server";

const address = () => screen.getByTestId("address").textContent;

beforeEach(() =>
  server.use(
    http.get(url("lookups/"), () => HttpResponse.json(lookups)),
    http.get(url("offers/O-2026-001/"), () => HttpResponse.json(offer)),
  ),
);

describe("live validation", () => {
  it("shows the rules of the API while typing, only for what was typed in", async () => {
    const { user } = renderApp("/app/offers/new");
    const email = await screen.findByLabelText("Email");
    expect(screen.queryByText("The name of the donor is required.")).not.toBeInTheDocument();
    await user.type(email, "leila@");
    expect(screen.getByText("Enter a valid email address.")).toBeInTheDocument();
    await user.type(email, "example.tn");
    expect(screen.queryByText("Enter a valid email address.")).not.toBeInTheDocument();
    await user.type(screen.getByLabelText(/^Properties/), "width 2");
    expect(screen.getByText('Line 1: write "name: value".')).toBeInTheDocument();
    await user.type(screen.getByLabelText("Quantity"), "0");
    expect(screen.getByText("The quantity is a whole number, 1 or more.")).toBeInTheDocument();
  });

  it("still lets the server judge", async () => {
    let sent = 0;
    server.use(
      http.post(url("offers/"), () => {
        sent += 1;
        return failure(400, "Please correct the errors below.", { "donor.name": ["From the server."] });
      }),
    );
    const { user } = renderApp("/app/offers/new");
    await user.type(await screen.findByLabelText("Email"), "wrong");
    await user.click(screen.getByRole("button", { name: "Save the offer" }));
    expect(await screen.findByText("From the server.")).toBeInTheDocument();
    expect(sent).toBe(1);
  });
});

describe("leaving a form", () => {
  it("asks first when something was typed, and lets stay or leave", async () => {
    const { user } = renderApp("/app/offers/new");
    await user.type(await screen.findByLabelText("Donor's name"), "Leila");
    const unload = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(unload);
    expect(unload.defaultPrevented).toBe(true);
    await user.click(screen.getByRole("link", { name: "Help" }));
    const dialog = screen.getByRole("dialog", { name: "Leave without saving?" });
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(address()).toBe("/app/offers/new");
    await user.click(screen.getByRole("link", { name: "Help" }));
    await user.click(screen.getByRole("button", { name: "Leave the page" }));
    await waitFor(() => expect(address()).toBe("/app/help"));
  });

  it("asks nothing for an untouched form, nor after a save", async () => {
    server.use(http.put(url("offers/O-2026-001/"), () => HttpResponse.json({ message: "Offer corrected." })));
    const { user } = renderApp("/app/offers/O-2026-001/edit");
    const name = await screen.findByLabelText("Donor's name");
    const unload = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(unload);
    expect(unload.defaultPrevented).toBe(false);
    await user.type(name, " B");
    await user.click(screen.getByRole("button", { name: "Save the changes" }));
    await waitFor(() => expect(address()).toBe("/app/offers/O-2026-001"));
  });
});

describe("a record changed by someone else", () => {
  const message = "This record was changed by someone else. Reload it.";

  it("is said in a dialog whose button reloads the page", async () => {
    server.use(http.put(url("offers/O-2026-001/"), () => failure(409, message)));
    const reload = vi.fn();
    vi.stubGlobal("location", { ...window.location, reload });
    const { user } = renderApp("/app/offers/O-2026-001/edit");
    await user.type(await screen.findByLabelText("Donor's name"), " B");
    await user.click(screen.getByRole("button", { name: "Save the changes" }));
    const dialog = await screen.findByRole("dialog", { name: "This record has changed" });
    expect(dialog).toHaveTextContent(message);
    await user.click(within(dialog).getByRole("button", { name: "Reload" }));
    expect(reload).toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it("keeps what was typed when the dialog is put aside", async () => {
    server.use(http.put(url("offers/O-2026-001/"), () => failure(409, message)));
    const { user } = renderApp("/app/offers/O-2026-001/edit");
    await user.type(await screen.findByLabelText("Donor's name"), " B");
    await user.click(screen.getByRole("button", { name: "Save the changes" }));
    await user.click(await screen.findByRole("button", { name: "Keep my text for now" }));
    expect(screen.queryByRole("dialog", { name: "This record has changed" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Donor's name")).toHaveValue("Leila B");
    expect(screen.getByRole("button", { name: "Reload" })).toBeInTheDocument();
  });
});

describe("offer lines", () => {
  it("are added and removed with a short animation", async () => {
    const { user } = renderApp("/app/offers/new");
    await user.click(await screen.findByRole("button", { name: "Add a line" }));
    await user.click(screen.getByRole("button", { name: "Remove line 2" }));
    expect(document.querySelector(".leaving")).not.toBeNull();
    await waitFor(() => expect(screen.queryByRole("heading", { name: "Line 2" })).not.toBeInTheDocument());
  });
});
