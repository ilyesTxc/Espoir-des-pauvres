/** The command palette, the instant search and the live updates (Step 20). */
import { expect, test } from "@playwright/test";
import { django, links, loggedIn, newOffer } from "./django";

test("the command palette and the list of shortcuts", async ({ page }) => {
  const reference = newOffer();
  await loggedIn(page);
  await page.keyboard.press("Control+k");
  const box = page.getByRole("combobox", { name: "Page or reference" });
  await expect(box).toBeFocused();
  await box.fill("stoc");
  await box.press("Enter");
  await expect(page.getByRole("heading", { name: "Stock by place" })).toBeVisible();
  await page.keyboard.press("Control+k");
  await box.fill(reference.toLowerCase());
  await box.press("Enter");
  await expect(page.getByRole("heading", { name: `Offer ${reference}` })).toBeVisible();
  await page.keyboard.press("?");
  await expect(page.getByRole("dialog", { name: "Keyboard shortcuts" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("the search answers while the member types, and its address can be reloaded", async ({ page }) => {
  const word = django<string>(`print(json.dumps(Item.objects.filter(status="IN_STOCK").first().description.split()[0]))`);
  await loggedIn(page);
  await page.goto("/app/search");
  await page.getByLabel("Keywords").pressSequentially(word);
  const found = page.getByRole("table", { name: "Items found" });
  await expect(found).toBeVisible();
  await page.getByLabel("Status").selectOption({ label: "In stock" });
  await expect(page).toHaveURL(/status=IN_STOCK/);
  await page.reload();
  await expect(page.getByLabel("Keywords")).toHaveValue(word);
  await expect(found).toBeVisible();
  await page.getByRole("button", { name: "Remove the filter Status: In stock" }).click();
  await expect(page).not.toHaveURL(/status=/);
});

test("a confirmation arrives while the offer is open", async ({ page, browser }) => {
  test.setTimeout(90_000);
  const reference = newOffer();
  django(`
offer = Offer.objects.get(reference="${reference}")
offer.planned_location = StorageLocation.objects.get(name="Garde-meuble Tunis")
offer.transport_needed = False
offer.save()
offer.accept(Member.objects.get(username="member"))
print(json.dumps(True))`);
  await loggedIn(page);
  await page.goto(`/app/offers/${reference}`);
  await expect(page.getByText("Awaiting confirmation").first()).toBeVisible();
  const phone = await browser.newPage({ viewport: { width: 375, height: 740 } });
  await phone.goto(links(reference)[0].url);
  await phone.getByRole("button", { name: "Confirm" }).click();
  await expect(phone.getByRole("img", { name: "Confirmed" })).toBeVisible();
  await phone.close();
  // Without a reload: the next read, at most 30 s later.
  await expect(page.getByText("The donor confirmed")).toBeVisible({ timeout: 40_000 });
  await expect(page.locator("main p > .badge").first()).toHaveText("Confirmed (awaiting delivery)");
});
