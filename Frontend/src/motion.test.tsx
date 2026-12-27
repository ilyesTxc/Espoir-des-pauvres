import { screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { renderApp } from "./test/render";

const css = readFileSync("src/index.css", "utf8");

describe("transitions", () => {
  it("fade each page in, without delaying what can be used", async () => {
    const { user } = renderApp("/app/dashboard");
    const heading = await screen.findByRole("heading", { name: "Dashboard" });
    expect(heading.closest(".page-enter")).not.toBeNull();
    await user.click(screen.getByRole("link", { name: "Help" }));
    expect(screen.getByRole("heading", { name: "Help" }).closest(".page-enter")).not.toBeNull();
  });

  it("are all cut when the reader asks for reduced motion", () => {
    const reduced = css.slice(css.indexOf("@media (prefers-reduced-motion: reduce)"));
    expect(reduced).toContain("animation: none !important");
    expect(reduced).toContain("transition: none !important");
  });
});
