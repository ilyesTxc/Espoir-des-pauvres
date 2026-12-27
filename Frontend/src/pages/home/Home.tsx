/**
 * The public home page: what the association does, from docs/specifications.md, and the way in
 * for members. There is no sign-up: accounts are created by an administrator. Nothing here waits
 * for data; the session is only asked to name the button.
 */

import { Archive, ChartColumn, ClipboardList, Gift, Handshake, Lock, PackageOpen, Route as Path, ShieldCheck, Truck, Warehouse, Link as LinkIcon } from "lucide-react";
import { useEffect } from "react";
import { Link } from "react-router";
import { useApi } from "../../api/hooks";
import type { Me } from "../../api/types";
import { Button, buttonClass } from "../../components/ui/Button";
import { SITE } from "../../config/site";
import { prefersReducedMotion } from "../../lib/motion";
import { useReveal } from "../../lib/useReveal";
import { LiveFigures } from "./LiveFigures";

const DESCRIPTION = "L'espoir des Pauvres is a Tunisian charity that helps people in difficulty with furniture and household goods given by donors.";

const SERVICE = [
  { icon: ClipboardList, title: "Donations are recorded, stored and redistributed", text: "Each offer of furniture, cutlery or appliances is recorded and examined. What is accepted is stored, then given to those in need." },
  { icon: Path, title: "Every item can be traced", text: "Each item has its own reference and its history: offer, acceptance, storage, moves and departure, with their dates." },
  { icon: ChartColumn, title: "Yearly figures are drawn up", text: "How many offers were received and accepted, and what was redistributed, year by year." },
];

const STEPS = [
  { icon: Gift, title: "Offer", text: "A donor offers furniture or household goods." },
  { icon: ClipboardList, title: "Acceptance", text: "A member of the association examines the offer and accepts or refuses it." },
  { icon: Handshake, title: "Confirmation by both sides", text: "Nothing is settled on one word only. This is the double verification: the member accepts, then the donor and the carriers confirm through a personal link. A link is valid for 7 days; without every answer in that time, the order expires." },
  { icon: Truck, title: "Transport", text: "The carriers bring the items to the storage place, or the donor does." },
  { icon: Warehouse, title: "Stock", text: "Each item receives its reference and enters the stock once it has arrived." },
  { icon: PackageOpen, title: "Redistribution", text: "The item leaves for someone who needs it, or for a sale that funds the association. The receiving side confirms too." },
];

const TRUST = [
  { icon: Archive, title: "Traceability", text: "Every action and every confirmation is kept with its date and time." },
  { icon: Lock, title: "Data for members only", text: "The details of donors and beneficiaries are visible only to logged-in members." },
  { icon: LinkIcon, title: "Secure links", text: "A confirmation link is personal, works once and expires." },
];

function useMeta() {
  useEffect(() => {
    document.title = `${SITE.name}: furniture and household goods for people in difficulty`;
    let meta = document.querySelector<HTMLMetaElement>('meta[name="description"]');
    if (!meta) {
      meta = document.head.appendChild(document.createElement("meta"));
      meta.name = "description";
    }
    meta.content = DESCRIPTION;
  }, []);
}

function Step({ index, icon: Icon, title, text }: (typeof STEPS)[number] & { index: number }) {
  const { ref, shown } = useReveal<HTMLLIElement>();
  return (
    <li ref={ref} className={`reveal flex gap-4 ${shown ? "reveal-shown" : ""}`}>
      <span className="flex flex-col items-center">
        <span className="flex size-12 shrink-0 items-center justify-center rounded-full bg-primary text-on-primary">
          <Icon aria-hidden className="size-6" />
        </span>
        {index < STEPS.length - 1 && <span aria-hidden className="w-0.5 flex-1 bg-control" />}
      </span>
      <div className="pb-8">
        <h3 className="text-lg font-semibold">
          {index + 1}. {title}
        </h3>
        <p className="text-muted">{text}</p>
      </div>
    </li>
  );
}

function howItWorks() {
  const section = document.getElementById("how-it-works");
  section?.scrollIntoView?.({ behavior: prefersReducedMotion() ? "auto" : "smooth" });
  section?.querySelector("h2")?.focus({ preventScroll: true });
}

export function Home() {
  useMeta();
  const me = useApi<Me>("me/");
  return (
    <div className="flex flex-col">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-3xl flex-col items-start gap-5 px-4 py-14 sm:py-20">
          <h1 className="text-4xl! sm:text-5xl!">{SITE.name}</h1>
          <p className="text-xl">We help people in difficulty with furniture and household goods.</p>
          <div className="flex flex-wrap gap-3">
            <Link to={me.data ? "/app/dashboard" : "/app/login"} className={buttonClass("primary")}>
              {me.data ? "Go to the app" : "Log in"}
            </Link>
            <Button onClick={howItWorks}>How it works</Button>
          </div>
        </div>
      </header>
      <main className="mx-auto flex w-full max-w-3xl flex-col gap-14 px-4 py-12">
        <section aria-labelledby="service" className="flex flex-col gap-4">
          <h2 id="service">What the association does</h2>
          <p>Offers of donated household items arrive often. The application replaces the paper tracking sheets, so that the association can tell at once what is in stock, what happened to each item and how many offers it received in the year.</p>
          <ul className="grid gap-4 sm:grid-cols-3">
            {SERVICE.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex flex-col gap-2 rounded-xl border border-line bg-surface p-4">
                <Icon aria-hidden className="size-7 text-primary" />
                <h3 className="font-semibold">{title}</h3>
                <p className="text-muted">{text}</p>
              </li>
            ))}
          </ul>
        </section>
        <section id="how-it-works" aria-labelledby="journey" className="flex scroll-mt-4 flex-col gap-6">
          <h2 id="journey" tabIndex={-1}>How a donation travels</h2>
          <ol className="flex flex-col">
            {STEPS.map((step, index) => (
              <Step key={step.title} index={index} {...step} />
            ))}
          </ol>
        </section>
        <section aria-labelledby="partners" className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-6">
          <h2 id="partners">For donors and partners</h2>
          <p>Donors, carriers, beneficiaries, dépôt-ventes and buyers do not need an account. When your answer is needed, you receive a personal link by email or SMS: open it, check the order, then confirm or refuse.</p>
        </section>
        <section aria-labelledby="trust" className="flex flex-col gap-4">
          <h2 id="trust">
            <ShieldCheck aria-hidden className="mr-2 inline size-6 text-primary" />
            Why you can trust it
          </h2>
          <ul className="grid gap-4 sm:grid-cols-3">
            {TRUST.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex flex-col gap-2">
                <Icon aria-hidden className="size-6 text-primary" />
                <h3 className="font-semibold">{title}</h3>
                <p className="text-muted">{text}</p>
              </li>
            ))}
          </ul>
        </section>
        <LiveFigures />
        <section aria-labelledby="contact" className="flex flex-col gap-3">
          <h2 id="contact">Contact</h2>
          <address className="not-italic">
            <p>{SITE.contact.address}</p>
            <p>{SITE.contact.phone}</p>
            <p>{SITE.contact.email}</p>
          </address>
        </section>
      </main>
      <footer className="border-t border-line bg-surface">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-3 px-4 py-6">
          <p className="font-semibold">{SITE.name}</p>
          <Link className="link" to="/app/help">
            Help (members)
          </Link>
          <p className="text-muted">A software engineering (Génie Logiciel) course project.</p>
        </div>
      </footer>
    </div>
  );
}
