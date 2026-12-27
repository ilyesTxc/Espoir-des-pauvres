import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { renderApp } from "../test/render";
import { failure, me, server, url } from "../test/server";

const anonymous = () => http.get(url("me/"), () => failure(401, "You are not logged in."));
const address = () => screen.getByTestId("address").textContent;

describe("session", () => {
  it("sends an anonymous visitor to the login page, then to the page asked for", async () => {
    server.use(anonymous(), http.post(url("login/"), () => HttpResponse.json(me)));
    const { user } = renderApp("/app/password");
    expect(await screen.findByRole("heading", { level: 1, name: "Log in" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Username"), "sami");
    await user.type(screen.getByLabelText("Password"), "a password");
    await user.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Change my password" })).toBeInTheDocument();
    expect(address()).toBe("/app/password");
  });

  it("shows the one message of a wrong login", async () => {
    server.use(anonymous(), http.post(url("login/"), () => failure(401, "Invalid username or password")));
    const { user } = renderApp("/app/login");
    await user.click(await screen.findByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid username or password");
  });

  it("goes back to the login page when the session has ended", async () => {
    server.use(http.post(url("password/"), () => failure(401, "You are not logged in.")));
    const { user } = renderApp("/app/password");
    await user.click(await screen.findByRole("button", { name: "Change my password" }));
    expect(await screen.findByText("Your session has ended. Please log in again.")).toBeInTheDocument();
    expect(address()).toBe("/app/login");
  });

  it("logs out", async () => {
    server.use(http.post(url("logout/"), () => HttpResponse.json({})));
    const { user } = renderApp("/app/dashboard");
    await user.click(await screen.findByRole("button", { name: "Log out" }));
    await waitFor(() => expect(address()).toBe("/app/login"));
  });

  it("says that the server cannot be reached, and tries again", async () => {
    let down = true;
    server.use(http.get(url("me/"), () => (down ? HttpResponse.error() : HttpResponse.json(me))));
    const { user } = renderApp("/app/dashboard");
    expect(await screen.findByRole("alert", {}, { timeout: 4000 })).toHaveTextContent("cannot be reached");
    down = false;
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
  });
});

describe("layout and dashboard", () => {
  it("shows the counts with links, the member and the unread notifications", async () => {
    renderApp("/app/dashboard");
    expect(await screen.findByRole("link", { name: /120\s*Items in stock/ })).toHaveAttribute("href", "/app/stock");
    expect(screen.getByText("Sami Ben Ali")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Notifications: 2 unread" })).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  });

  it("shows Administration to administrators only, and opens the menu drawer", async () => {
    const { user } = renderApp("/app/dashboard");
    await screen.findByRole("heading", { name: "Dashboard" });
    expect(screen.queryByRole("link", { name: "Administration" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Open the menu" }));
    expect(within(screen.getByRole("dialog")).getByRole("link", { name: "Offers" })).toBeInTheDocument();
  });

  it("opens the help from the top bar", async () => {
    const { user } = renderApp("/app/dashboard");
    await user.click(await screen.findByRole("link", { name: "Help" }));
    expect(screen.getByRole("heading", { level: 1, name: "Help" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Frequent questions" })).toBeInTheDocument();
    await user.click(screen.getByText("Why was I logged out?"));
    expect(screen.getByText(/one hour without activity/)).toBeVisible();
  });

  it("has a page for unknown addresses", async () => {
    renderApp("/app/nothing");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });
});
