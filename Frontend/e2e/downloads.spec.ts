import { expect, test } from "@playwright/test";
import { loggedIn, newOffer } from "./django";

test("a PDF is downloaded under its name", async ({ page }) => {
  const reference = newOffer();
  await loggedIn(page);
  await page.goto(`/app/offers/${reference}`);
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Print as PDF" }).click();
  expect((await download).suggestedFilename()).toMatch(/\.pdf$/);
});
