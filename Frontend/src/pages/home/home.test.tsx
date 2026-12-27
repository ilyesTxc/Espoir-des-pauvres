import { render, screen } from "@testing-library/react";
import { http } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";
import { renderApp } from "../../test/render";
import { failure, server, url } from "../../test/server";
import { Contact } from "./Contact";
import { LiveFigures } from "./LiveFigures";

const anonymous = () => server.use(http.get(url("me/"), () => failure(401, "You are not logged in.")));
const address = () => screen.getByTestId("address").textContent;

afterEach(() => vi.unstubAllGlobals());

describe("public home page", () => {
  it("is shown without login, with a way to log in and no way to sign up", async () => {
    anonymous();
    const { user } = renderApp("/app");
    expect(screen.getByRole("heading", { level: 1, name: "L'espoir des Pauvres" })).toBeInTheDocument();
    expect(screen.getByText(/do not need an account/)).toBeInTheDocument();
    expect(screen.getByText(/valid for 7 days/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /sign up|register|create/i })).not.toBeInTheDocument();
    expect(document.querySelector('meta[name="description"]')).toHaveAttribute("content", expect.stringContaining("charity"));
    await user.click(screen.getByRole("link", { name: "Log in" }));
    expect(address()).toBe("/app/login");
  });

  it("offers a logged-in member the way to the application", async () => {
    const { user } = renderApp("/app");
    await user.click(await screen.findByRole("link", { name: "Go to the app" }));
    expect(address()).toBe("/app/dashboard");
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
  });

  it("scrolls to the explanation, without animation when motion is reduced", async () => {
    anonymous();
    vi.stubGlobal("matchMedia", () => ({ matches: true }));
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    const { user } = renderApp("/app");
    await user.click(screen.getByRole("button", { name: "How it works" }));
    expect(scroll).toHaveBeenCalledWith({ behavior: "auto" });
    expect(screen.getByRole("heading", { name: "How a donation travels" })).toHaveFocus();
    expect(document.querySelectorAll(".reveal:not(.reveal-shown)")).toHaveLength(0);
  });

  it("has no contact section until real details are set", async () => {
    anonymous();
    renderApp("/app");
    expect(screen.queryByRole("heading", { name: "Contact" })).not.toBeInTheDocument();
    const { container } = render(<Contact contact={{ address: "", phone: " ", email: "" }} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("shows the contact details that are set, and only those", () => {
    render(<Contact contact={{ address: "1 rue de Tunis", phone: "", email: "a@example.tn" }} />);
    expect(screen.getByRole("heading", { name: "Contact" })).toBeInTheDocument();
    expect(screen.getByText("1 rue de Tunis").parentElement?.children).toHaveLength(2);
  });

  it("hides the live figures while there is none", () => {
    const { container } = render(<LiveFigures />);
    expect(container).toBeEmptyDOMElement();
  });
});
