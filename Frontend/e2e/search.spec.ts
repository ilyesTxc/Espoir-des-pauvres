/** Feature: Search the stock (US21), and the 2 seconds with 10,000 items (NFR1). */
import { expect, test } from "@playwright/test";
import { django, loggedIn } from "./django";

test.beforeAll(() => {
  django(`
tables, _ = Category.objects.get_or_create(name="Tables")
line = OfferLine.objects.order_by("pk").first()
place = StorageLocation.objects.get(name="Garde-meuble Tunis")
shop = ConsignmentShop.objects.get()
for ref, width, location, status in [("T1", 1.2, place, "IN_STOCK"), ("T2", 0.8, shop, "AT_CONSIGNMENT"), ("T3", 1.5, place, "LEFT")]:
    Item.objects.get_or_create(reference=ref, defaults={"category": tables, "description": "table " + ref,
        "properties": {"width": width}, "current_location": location, "status": status, "line": line})
print(json.dumps(True))`);
});

test("Search by property", async ({ page }) => {
  await loggedIn(page);
  await page.goto("/app/search");
  // When the member searches category "Tables" with width greater than 1 m
  await page.getByLabel("Category").selectOption({ label: "Tables" });
  await page.getByLabel("Property", { exact: true }).fill("width");
  await page.getByLabel("Operator").selectOption(">");
  await page.getByLabel("Value").fill("1");
  const started = Date.now();
  await page.getByRole("button", { name: "Search" }).click();
  const results = page.getByRole("table", { name: "Items found" });
  // Then only "T1" is listed with its reference and location
  await expect(results.getByRole("row", { name: /T1.*Garde-meuble Tunis/ })).toBeVisible();
  // And the result is shown in under 2 seconds
  expect(Date.now() - started).toBeLessThan(2000);
  await expect(results.getByRole("row")).toHaveCount(2);
});

test("No result", async ({ page }) => {
  await loggedIn(page);
  await page.goto("/app/search");
  await page.getByLabel("Keywords").fill("piano");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page.getByText("No item found")).toBeVisible();
});

const PAGES = [
  { path: "/app/dashboard", ready: "Items in stock" },
  { path: "/app/stock", ready: "Page 1 of" },
  { path: "/app/search?keywords=bulk&p-TOTAL_FORMS=0&p-INITIAL_FORMS=0", ready: "Page 1 of" },
  { path: "/app/offers", ready: "in total" },
  { path: "/app/redistributions", ready: "in total" },
  { path: "/app/statistics", ready: "Parts to print" },
];

test("every main page is shown in under 2 seconds with 10,000 items", async ({ page }, info) => {
  expect(django<number>("print(json.dumps(Item.objects.count()))")).toBeGreaterThanOrEqual(10_000);
  await loggedIn(page);
  for (const { path, ready } of PAGES) {
    const started = Date.now();
    await page.goto(path);
    await expect(page.getByText(ready).first()).toBeVisible();
    const took = Date.now() - started;
    info.annotations.push({ type: "time", description: `${path}: ${took} ms` });
    console.log(`  ${path}: ${took} ms`);
    expect(took, path).toBeLessThan(2000);
  }
});
