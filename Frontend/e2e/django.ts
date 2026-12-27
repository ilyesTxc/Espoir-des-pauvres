/** What a user cannot do in the browser: prepare data and make time pass. */
import { expect, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";

const backend = path.resolve(import.meta.dirname, "../../Backend");
const venv = path.join(backend, ".venv/bin/python");

function manage(...args: string[]): string {
  return execFileSync(existsSync(venv) ? venv : "python", ["manage.py", ...args], { cwd: backend, env: process.env, encoding: "utf8" });
}

/** Runs Python in the application and returns the JSON its last line prints. */
export function django<T>(code: string): T {
  const out = manage("shell", "-v", "0", "-c", `import json, datetime as dt\nfrom django.utils import timezone\nfrom app.models import *\nfrom app.services import *\n${code}`);
  return JSON.parse(out.trim().split("\n").at(-1) ?? "null") as T;
}

export const dailyCheck = () => manage("expire_orders");

export async function logIn(page: Page, password = process.env.DEMO_PASSWORD ?? "") {
  await page.goto("/app/login");
  await page.getByLabel("Username").fill("member");
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();
}

export async function loggedIn(page: Page) {
  await logIn(page);
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
}

/** An offer in progress with one line "4 kitchen chairs". */
export function newOffer(): string {
  return django<string>(`
member = Member.objects.get(username="member")
offer = OfferService().create_offer(member, {"name": "Sonia Gharbi", "phone": "98 000 111", "email": "sonia@example.tn"},
    [{"category": Category.objects.get(name="Furniture"), "nature": "kitchen chair", "quantity": 4}])
print(json.dumps(offer.reference))`);
}

/** The links of the current round of an order, by party. */
export function links(reference: string): { party: string; url: string }[] {
  return django(`
offer = Offer.objects.get(reference="${reference}")
print(json.dumps([{"party": c.party_type, "url": "/confirm/" + c.token} for c in offer.current_confirmations().order_by("pk")]))`);
}

/** As if the confirmation links of the offer had been sent more than 7 days ago. */
export function ageLinks(reference: string) {
  django(`
offer = Offer.objects.get(reference="${reference}")
past = timezone.now() - dt.timedelta(days=1)
offer.current_confirmations().update(expires_at=past)
Order.objects.filter(pk=offer.pk).update(expires_at=past)
print(json.dumps(True))`);
}
