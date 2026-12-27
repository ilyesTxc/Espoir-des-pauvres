/** The public home page (Step 20). */
import { expect, test } from "@playwright/test";
import { loggedIn } from "./django";

test("a visitor reads it, finds how it works, and goes to log in", async ({ page }) => {
  await page.goto("/app/");
  await expect(page).toHaveTitle(/^L'espoir des Pauvres: furniture/);
  await expect(page.getByRole("heading", { level: 1, name: "L'espoir des Pauvres" })).toBeVisible();
  const journey = page.getByRole("heading", { name: "How a donation travels" });
  await expect(journey).not.toBeInViewport();
  await page.getByRole("button", { name: "How it works" }).click();
  await expect(journey).toBeInViewport();
  // The steps appear as they are reached.
  const last = page.getByRole("heading", { name: "6. Redistribution" });
  await last.scrollIntoViewIfNeeded();
  await expect(last.locator("xpath=ancestor::li")).toHaveCSS("opacity", "1");
  await expect(page.getByRole("link", { name: /sign up|register|create/i })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: /^In \d{4}$/ })).toBeVisible();
  await expect(page.getByText(/offers? received/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Contact" })).toHaveCount(0);
  await page.getByRole("link", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Log in" })).toBeVisible();
});

test("a logged-in member is sent to the application", async ({ page }) => {
  await loggedIn(page);
  await page.goto("/app/");
  await expect(page.getByRole("link", { name: "Log in" })).toHaveCount(0);
  await page.getByRole("link", { name: "Go to the app" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});
