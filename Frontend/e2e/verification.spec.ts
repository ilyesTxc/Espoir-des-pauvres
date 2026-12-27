/** Feature: Double verification of an accepted offer (US06, US07, US08, US10). */
import { expect, test, type Page } from "@playwright/test";
import { ageLinks, dailyCheck, django, links, loggedIn, newOffer } from "./django";

async function accept(page: Page, reference: string, carrier = true) {
  await page.goto(`/app/offers/${reference}`);
  await page.getByRole("radio", { name: "Yes" }).check();
  await page.getByLabel("Planned storage place").selectOption({ label: "Garde-meuble Tunis" });
  const day = new Date(Date.now() + 3 * 86_400_000).toISOString().slice(0, 10);
  await page.getByLabel("Transport date").fill(day);
  if (carrier) await page.getByLabel("Ali Carrier").check();
  await page.getByRole("button", { name: "Save the decision" }).click();
}

const state = (page: Page, label: string) => expect(page.locator("main p > .badge").first()).toHaveText(label);

const stockOf = (reference: string) =>
  django<string[]>(`print(json.dumps(list(Item.objects.filter(line__offer__reference="${reference}").values_list("reference", flat=True))))`);

async function accepted(page: Page) {
  const reference = newOffer();
  await loggedIn(page);
  await accept(page, reference);
  await state(page, "Awaiting confirmation");
  return reference;
}

test("The member accepts, the donor has not confirmed yet", async ({ page }) => {
  const reference = await accepted(page);
  // And a confirmation link is sent to the donor and to each carrier
  expect(links(reference).map((link) => link.party)).toEqual(["DONOR", "CARRIER"]);
  // And the item is not in the stock yet
  expect(stockOf(reference)).toHaveLength(0);
});

test("All parties confirm, then the items are delivered", async ({ page, browser }) => {
  const reference = await accepted(page);
  // When the donor and every carrier confirm through their links (on a phone, without login)
  const phone = await browser.newPage({ viewport: { width: 375, height: 740 } });
  for (const link of links(reference)) {
    await phone.goto(link.url);
    await phone.getByRole("button", { name: "Confirm" }).click();
    await expect(phone.getByRole("heading", { name: "Thank you" })).toBeVisible();
  }
  await page.reload();
  await state(page, "Confirmed (awaiting delivery)");
  expect(stockOf(reference)).toHaveLength(0);
  // When the carrier confirms the delivery to the garde-meuble
  await phone.goto(links(reference)[1].url);
  await phone.getByRole("button", { name: "Confirm the delivery" }).click();
  await expect(phone.getByRole("heading", { name: "Thank you" })).toBeVisible();
  await phone.close();
  // Then 4 items are created in the stock, each with its own unique reference
  expect(new Set(stockOf(reference)).size).toBe(4);
  // And each confirmation is recorded in the history with its date and time
  await page.reload();
  const history = page.getByRole("table", { name: "Confirmations of the current round" });
  await expect(history.getByRole("cell", { name: /\d{2}\/\d{2}\/\d{4} \d{2}:\d{2}/ }).first()).toBeVisible();
  await state(page, "Received");
});

test("The donor refuses", async ({ page, browser }) => {
  const reference = await accepted(page);
  const phone = await browser.newPage();
  await phone.goto(links(reference)[0].url);
  await phone.getByRole("button", { name: "Refuse" }).click();
  await phone.getByLabel("Reason for refusal").fill("We are moving later.");
  await phone.getByRole("button", { name: "Send my refusal" }).click();
  await phone.getByRole("button", { name: "Yes, refuse" }).click();
  await expect(phone.getByRole("heading", { name: "Thank you" })).toBeVisible();
  await phone.close();
  // Then the offer goes back to "In progress", and the member sees that the donor refused
  await page.reload();
  await state(page, "In progress");
  await expect(page.getByText("We are moving later.").first()).toBeVisible();
  await page.goto("/app/notifications");
  await expect(page.getByText(/We are moving later|refus/i).first()).toBeVisible();
});

test("Nobody confirms within 7 days", async ({ page }) => {
  const reference = await accepted(page);
  ageLinks(reference);
  // When the daily check runs
  dailyCheck();
  await page.reload();
  await state(page, "Expired");
  // And the offer no longer appears in the list of offers to process
  await page.goto("/app/offers");
  await expect(page.getByRole("table", { name: "Offers" })).toBeVisible();
  await expect(page.getByRole("link", { name: reference })).toHaveCount(0);
  // And it is still counted in the statistics
  await page.goto("/app/statistics");
  const offers = page.getByRole("table", { name: /Offers received/ });
  await expect(offers.getByRole("row", { name: /Expired/ })).toContainText(/[1-9]/);
});

test("Expired link", async ({ page }) => {
  const reference = await accepted(page);
  const [donor] = links(reference);
  ageLinks(reference);
  await page.goto(donor.url);
  await expect(page.getByRole("alert")).toHaveText("This link has expired");
  // And no confirmation is recorded
  await expect(page.getByRole("button", { name: "Confirm" })).toHaveCount(0);
});

test("Incomplete acceptance details", async ({ page }) => {
  const reference = newOffer();
  await loggedIn(page);
  // When the member sets acceptance to "Yes" without any carrier
  await accept(page, reference, false);
  // Then the missing fields are highlighted
  await expect(page.getByText("Required: at least one carrier.")).toBeVisible();
  // And the offer stays "In progress"
  await page.reload();
  await state(page, "In progress");
});
