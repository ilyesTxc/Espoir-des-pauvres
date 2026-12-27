/** Feature: Log in (US01, US02). */
import { expect, test } from "@playwright/test";
import { django, loggedIn, logIn } from "./django";

test("Successful login", async ({ page }) => {
  await logIn(page);
  // Then the main menu is displayed
  await expect(page.getByRole("navigation", { name: "Modules" })).toBeVisible();
  // And the login is recorded with its date and time
  expect(django<boolean>(`print(json.dumps(Member.objects.get(username="member").last_login is not None))`)).toBe(true);
});

test("Wrong password", async ({ page }) => {
  await logIn(page, "not the password");
  await expect(page.getByRole("alert")).toHaveText("Invalid username or password");
  // And no session is opened
  await page.goto("/app/offers");
  await expect(page.getByRole("heading", { name: "Log in" })).toBeVisible();
});

test("Session expired", async ({ page }) => {
  await loggedIn(page);
  // Given a logged-in member inactive for longer than the session timeout
  django(`
from django.contrib.sessions.models import Session
Session.objects.update(expire_date=timezone.now() - dt.timedelta(minutes=1))
print(json.dumps(True))`);
  // When the member opens any page
  await page.getByRole("navigation", { name: "Modules" }).getByRole("link", { name: "Offers" }).click();
  // Then the login page is displayed
  await expect(page.getByRole("heading", { name: "Log in" })).toBeVisible();
});
