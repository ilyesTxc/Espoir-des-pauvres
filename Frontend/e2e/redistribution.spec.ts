/** Feature: Redistribute an item (US15, US16). */
import { expect, test } from "@playwright/test";
import { django, loggedIn } from "./django";

const newItem = () =>
  django<string>(`
member = Member.objects.get(username="member")
service = OfferService()
offer = service.create_offer(member, {"name": "Amine", "phone": "97 000 222"},
    [{"category": Category.objects.get(name="Furniture"), "nature": "table", "quantity": 1}], transport_needed=False)
offer.planned_location = StorageLocation.objects.get(name="Garde-meuble Tunis")
offer.save()
offer.accept(member)
for c in offer.current_confirmations():
    ConfirmationService().confirm(c.token)
print(json.dumps(service.confirm_receipt(member, offer.pk)[0].reference))`);

test("Direct gift confirmed by the beneficiary and the carrier", async ({ page, browser }) => {
  const reference = newItem();
  await loggedIn(page);
  await page.goto(`/app/stock/items/${reference}`);
  await page.getByRole("link", { name: "Redistribute" }).click();
  // When the member records a direct gift with requester, beneficiary and transport data
  await page.getByRole("radio", { name: "Direct gift" }).check();
  await page.getByLabel("Requester").selectOption({ label: "Local School" });
  await page.getByLabel("Beneficiary").selectOption({ label: "Sana Family" });
  await page.getByLabel("Request date").fill(new Date().toISOString().slice(0, 10));
  await page.getByLabel("Transport date (if any)").fill(new Date(Date.now() + 2 * 86_400_000).toISOString().slice(0, 10));
  await page.getByLabel("Ali Carrier").check();
  await page.getByRole("button", { name: "Save the redistribution" }).click();
  // Then the item is shown as "awaiting confirmation"
  await expect(page.locator("main p > .badge").first()).toHaveText("Awaiting confirmation");
  const links = django<{ party: string; url: string }[]>(`
item = Item.objects.get(reference="${reference}")
r = Redistribution.objects.get(item=item)
print(json.dumps([{"party": c.party_type, "url": "/confirm/" + c.token} for c in r.current_confirmations().order_by("pk")]))`);
  // And a confirmation link is sent to the beneficiary and to each carrier
  expect(links.map((link) => link.party).sort()).toEqual(["BENEFICIARY", "CARRIER"]);
  const phone = await browser.newPage({ viewport: { width: 375, height: 740 } });
  const confirm = async (party: string) => {
    await phone.goto(links.find((link) => link.party === party)!.url);
    await phone.getByRole("button", { name: "Confirm" }).click();
    await expect(phone.getByRole("heading", { name: "Thank you" })).toBeVisible();
  };
  // When the beneficiary confirms receipt through the link
  await confirm("BENEFICIARY");
  await page.reload();
  await expect(page.locator("main p > .badge").first()).toHaveText("Awaiting confirmation");
  // And the item is still reserved in the stock
  await page.goto(`/app/stock/items/${reference}`);
  await expect(page.locator("main p > .badge").first()).toHaveText("Reserved");
  // When the carrier confirms the delivery through the link
  await confirm("CARRIER");
  await phone.close();
  // Then the item leaves the stock permanently
  await page.reload();
  await expect(page.locator("main p > .badge").first()).toHaveText("Left");
  // And the departure and both confirmations appear in the item history
  const history = page.locator("ol");
  await expect(history.getByText("Departure")).toBeVisible();
  await expect(history.getByText(/Beneficiary Sana Family/).first()).toBeVisible();
  await expect(history.getByText(/Carrier Ali Carrier/).first()).toBeVisible();
});

test("Item no longer in stock", async ({ page }) => {
  // Given the item has already left the association
  const reference = newItem();
  django(`
item = Item.objects.get(reference="${reference}")
item.reserve(member=Member.objects.get(username="member"))
item.leave(member=Member.objects.get(username="member"))
print(json.dumps(True))`);
  await loggedIn(page);
  // When the member tries to redistribute it
  await page.goto(`/app/redistributions/new/${reference}`);
  // Then the message "This item is no longer in stock" is shown
  await expect(page.getByRole("alert")).toHaveText("This item is no longer in stock");
  // And nothing is recorded
  await expect(page.getByRole("button", { name: "Save the redistribution" })).toHaveCount(0);
});
