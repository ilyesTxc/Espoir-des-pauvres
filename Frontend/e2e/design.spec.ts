/**
 * The design requirements on every page: one <h1>, no horizontal scrolling from 375 px to
 * 1440 px, and no accessibility violation (WCAG 2 A and AA, contrast included) in both themes.
 * SCREENSHOTS=1 also writes docs/web-app/screenshots/.
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import path from "node:path";
import { django, links, loggedIn, newOffer } from "./django";

const folder = path.resolve(import.meta.dirname, "../../docs/web-app/screenshots");

async function check(page: Page, name: string) {
  await expect(page.locator("h1"), name).toHaveCount(1);
  await expect(page.locator("[aria-busy=true]")).toHaveCount(0);
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme });
    for (const width of [375, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `${name} scrolls sideways at ${width}px`).toBeLessThanOrEqual(0);
      const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
      const found = violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
      expect(found, `${name} at ${width}px, ${colorScheme}`).toEqual([]);
    }
  }
  if (process.env.SCREENSHOTS) {
    for (const [suffix, width, colorScheme] of [["", 1440, "light"], ["-phone", 375, "light"], ["-dark", 1440, "dark"]] as const) {
      await page.emulateMedia({ colorScheme });
      await page.setViewportSize({ width, height: 900 });
      await page.screenshot({ path: path.join(folder, `${name}${suffix}.png`) });
    }
  }
  await page.emulateMedia({ colorScheme: "light" });
  await page.setViewportSize({ width: 1280, height: 900 });
}

test("public pages", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" }); // nothing is measured half faded
  await page.goto("/app");
  await check(page, "home-visitor");
  await page.goto("/app/login");
  await check(page, "login");
  const reference = newOffer();
  django(`
offer = Offer.objects.get(reference="${reference}")
offer.planned_location = StorageLocation.objects.get(name="Garde-meuble Tunis")
offer.transport_needed = False
offer.save()
offer.accept(Member.objects.get(username="member"))
print(json.dumps(True))`);
  await page.goto(links(reference)[0].url);
  await expect(page.getByRole("button", { name: "Confirm" })).toBeVisible();
  await check(page, "confirmation");
});

test("pages of a member and of an administrator", async ({ page }) => {
  test.setTimeout(240_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  const reference = newOffer();
  const redistribution = django<number | null>(`
r = Redistribution.objects.order_by("pk").first()
if r is None:
    item = Item.objects.filter(status="IN_STOCK").order_by("reference").first()
    r = RedistributionService().record(Member.objects.get(username="member"), item.reference, "BIANNUAL_SALE", {"buyer_name": "Ali"})
print(json.dumps(r.pk))`);
  const item = django<string>(`print(json.dumps(Item.objects.filter(status="IN_STOCK").order_by("-reference").first().reference))`);
  await loggedIn(page);
  const visit = async (name: string, address: string) => {
    await page.goto(address);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await check(page, name);
  };
  await visit("home", "/app");
  await visit("dashboard", "/app/dashboard");
  await visit("offers", "/app/offers");
  await visit("offer-new", "/app/offers/new");
  await visit("offer", `/app/offers/${reference}`);
  await visit("offer-edit", `/app/offers/${reference}/edit`);
  await visit("stock", "/app/stock");
  await visit("item", `/app/stock/items/${item}`);
  await visit("search", "/app/search?p-TOTAL_FORMS=0&p-INITIAL_FORMS=0");
  await visit("redistributions", "/app/redistributions");
  await visit("redistribution-new", `/app/redistributions/new/${item}`);
  await visit("redistribution", `/app/redistributions/${redistribution}`);
  await visit("statistics", "/app/statistics");
  await visit("notifications", "/app/notifications");
  await visit("password", "/app/password");
  await visit("help", "/app/help");
  await visit("not-found", "/app/nothing");
  await visit("forbidden", "/app/administration");

  django(`Member.objects.filter(username="member").update(is_staff=True)\nprint(json.dumps(True))`);
  try {
    await visit("admin-accounts", "/app/administration");
    await visit("admin-reference", "/app/administration/reference/categories");
    await visit("admin-report", "/app/administration/annual-report");
    await visit("admin-backups", "/app/administration/backups");
  } finally {
    django(`Member.objects.filter(username="member").update(is_staff=False)\nprint(json.dumps(True))`);
  }
});

test("the menu is a drawer under 768 px and is reached with the keyboard", async ({ page }) => {
  await loggedIn(page);
  await page.setViewportSize({ width: 375, height: 800 });
  await page.getByRole("button", { name: "Open the menu" }).press("Enter");
  await page.getByRole("dialog").getByRole("link", { name: "Stock" }).press("Enter");
  await expect(page.getByRole("heading", { name: "Stock by place" })).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.locator("main")).toBeFocused();
});
