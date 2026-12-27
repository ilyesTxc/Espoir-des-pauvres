import {
  ChartColumn,
  Gift,
  HandHeart,
  Package,
  Search,
  Settings,
  ShieldCheck,
  ShoppingBag,
  Store,
  Truck,
  UserCog,
  Users,
  type LucideIcon,
} from "lucide-react";

/** Address of the running Django application (Backend/run_demo.sh). */
export const APP_URL: string = (import.meta.env.VITE_APP_URL ?? "http://localhost:8000").replace(/\/$/, "");
export const appLink = (path: string) => `${APP_URL}${path}`;
export const LOGIN_URL = appLink("/login/");

export interface Feature {
  title: string;
  description: string;
  steps: string[];
  /** A page of the application that does it (members only). */
  path?: string;
  ref: string; // the functionality in the specification (F1.1...)
}

export interface ConfirmationStep {
  prompt: string;
  confirmLabel: string;
  inputs?: { name: string; label: string; type: "date" | "number" }[];
  result: string;
}

export interface Actor {
  id: string;
  name: string;
  kind: "primary" | "secondary";
  icon: LucideIcon;
  gradient: string; // Tailwind gradient classes
  tagline: string;
  access: string;
  features: Feature[];
  /** Secondary actors: what their personal link page asks, simulated on their page. */
  confirmation?: {
    order: string;
    rows: [string, string][];
    steps: ConfirmationStep[];
  };
}

export const actors: Actor[] = [
  {
    id: "member",
    name: "Association member",
    kind: "primary",
    icon: Users,
    gradient: "from-violet-500 to-indigo-600",
    tagline: "Runs the association's day: records offers, keeps the stock and redistributes donations.",
    access: "Logs in with a username and password. The session closes after 1 hour without activity; 5 failed logins block the address for 15 minutes.",
    features: [
      {
        ref: "F1.1",
        title: "Record an offer",
        description: "A donor phones or comes in: the member fills the sheet with the donor and one line per kind of item.",
        steps: ["Enter the donor (a known donor is found by phone).", "Add 1 to n lines: category, nature, quantity, description, properties.", "Say whether a transport is needed.", "The offer gets a reference such as O-2026-015."],
        path: "/offers/new/",
      },
      {
        ref: "F1.2 – F1.3",
        title: "Decide on an offer",
        description: "Yes, No or In progress. Yes needs the acceptance details: date, planned garde-meuble, transport date, carriers and vehicles.",
        steps: ["Open the offer from the list of offers to process.", "Choose Yes and fill the acceptance details.", "Missing details are highlighted on their fields.", "Yes sends personal links to the donor and to each carrier (valid 7 days)."],
        path: "/offers/",
      },
      {
        ref: "F1.7",
        title: "Follow the confirmations",
        description: "Each party's answer appears on the offer. A refusal sends the offer back to In progress; without answers it expires after 7 days.",
        steps: ["See every confirmation with its state on the offer sheet.", "Get a notification for each refusal and each confirmed order.", "Pass on the links of the parties without email (Notifications page)."],
        path: "/notifications/",
      },
      {
        ref: "F1.6 · F2.2",
        title: "Print the sheets",
        description: "A4 PDF: donation tracking sheet, reception shuttle sheet, referencing sheet and one sheet per item with its reference.",
        steps: ["Open an offer or an item.", "Use the Documents buttons.", "The PDF opens ready to print or download."],
        path: "/offers/",
      },
      {
        ref: "F2.1 · F2.10",
        title: "Stock and history",
        description: "The stock grouped by place, and for each item its full path with dates and who did what.",
        steps: ["Open the stock: one card per place.", "Open an item: status, place, offer and properties.", "Read its history as a timeline, change its place if needed."],
        path: "/stock/",
      },
      {
        ref: "F3.1 – F3.4",
        title: "Search the stock",
        description: "Someone phones with a need: find the item in seconds by category, keywords or properties (width > 1...).",
        steps: ["Choose a category or type words of the description.", "Add property conditions if needed.", "See the place and status of each result."],
        path: "/search/",
      },
      {
        ref: "F2.4 – F2.8",
        title: "Redistribute an item",
        description: "Four destinations: garde-meuble, bi-annual sale, dépôt-vente or direct gift. The item is reserved until the receiving party confirms.",
        steps: ["Open the item and choose Redistribute.", "Pick one of the four destinations and fill its form.", "The receiving party gets a personal link.", "Print the redistribution shuttle sheet."],
        path: "/redistributions/",
      },
      {
        ref: "F2.13",
        title: "Take back from a dépôt-vente",
        description: "An unsold item at a dépôt-vente is still searchable and can come back to the garde-meuble.",
        steps: ["Find the item (marked 'can be taken back').", "Choose Take back and the garde-meuble.", "The move is written in its history."],
        path: "/stock/",
      },
      {
        ref: "F4.1 – F4.8",
        title: "Statistics of the year",
        description: "Offers received and accepted, by category, donors and beneficiaries, departures by destination, stock evolution.",
        steps: ["Choose a year.", "Read the tables and their bar charts.", "Print or export all or part of them as PDF."],
        path: "/statistics/",
      },
    ],
  },
  {
    id: "administrator",
    name: "Administrator",
    kind: "primary",
    icon: UserCog,
    gradient: "from-indigo-500 to-blue-600",
    tagline: "A member with the administrator role: everything a member does, plus accounts, settings and data safety.",
    access: "Logs in like a member. The Administration entry of the menu appears for administrators only.",
    features: [
      {
        ref: "F5.7",
        title: "Manage the accounts",
        description: "Create member accounts, change them, give or remove the administrator role, set a new password, deactivate or reactivate.",
        steps: ["Open Administration › Accounts and backups.", "Create an account or change one.", "A deactivated member is logged out at once."],
        path: "/administration/",
      },
      {
        ref: "F5.4",
        title: "Reference data",
        description: "The lists the forms use: categories, garde-meubles, dépôt-ventes, carriers, vehicles, beneficiaries and requesters.",
        steps: ["Open Administration › Reference data.", "Add or change an element.", "An element still in use is never deleted."],
        path: "/administration/settings/",
      },
      {
        ref: "F5.1 – F5.2",
        title: "Backup and restore",
        description: "An automatic backup every night, a manual one on demand, download, and restore with a safety backup made first.",
        steps: ["Make a backup now or download one.", "Restore a backup after confirming the warning.", "Everybody logs in again after a restore."],
        path: "/administration/",
      },
      {
        ref: "F5.3",
        title: "Annual report",
        description: "The A4 PDF of a year: the period and every part of the statistics, to archive the year.",
        steps: ["Open Administration › Annual report.", "Choose the year.", "Download the PDF."],
        path: "/administration/annual-report/",
      },
    ],
  },
  {
    id: "donor",
    name: "Donor",
    kind: "secondary",
    icon: Gift,
    gradient: "from-fuchsia-500 to-violet-600",
    tagline: "Offers furniture, appliances or other goods to the association.",
    access: "No account. Receives a personal link by email or SMS when the offer is accepted.",
    features: [
      { ref: "F1.1", title: "Offers a donation", description: "Their name, phone, address and the offered items are recorded on the offer sheet.", steps: ["Contacts the association.", "A member records the offer."] },
      { ref: "F1.7", title: "Confirms the accepted offer", description: "Opens the link, checks the items and the pickup, and confirms or refuses with a reason.", steps: ["Opens the personal link (valid 7 days).", "Reads the order: date, place, items.", "Confirms, or refuses with a reason: the offer goes back to In progress."] },
      { ref: "F1.4", title: "Brings the items, or hands them to the carrier", description: "Without transport the donor brings the items and the member confirms their receipt.", steps: ["Items enter the stock only when their delivery is confirmed.", "One item per unit, each with a unique reference."] },
    ],
    confirmation: {
      order: "O-2026-003",
      rows: [["Reception date", "07/12/2026"], ["Planned storage place", "Garde-meuble Tunis"], ["Items", "1 × wardrobe"]],
      steps: [{ prompt: "The association asks you to confirm your part of this order, as the donor.", confirmLabel: "I confirm", result: "Your confirmation of order O-2026-003 has been recorded." }],
    },
  },
  {
    id: "carrier",
    name: "Carrier",
    kind: "secondary",
    icon: Truck,
    gradient: "from-blue-500 to-indigo-600",
    tagline: "Transports the items: picking them up from donors and delivering them to people in need.",
    access: "No account. A personal link for each transport, then a follow-up step on the same link.",
    features: [
      { ref: "F1.7", title: "Confirms the pickup", description: "Confirms the accepted offer and its transport date, or refuses with a reason.", steps: ["Opens the link.", "Checks the date, the place and the items.", "Confirms or refuses."] },
      { ref: "F1.4", title: "Confirms the delivery", description: "Once every party confirmed, the same link asks to confirm the delivery: the items enter the stock.", steps: ["Delivers to the garde-meuble.", "Confirms the delivery on the link.", "One item per unit is created in the stock."] },
      { ref: "F2.12", title: "Confirms the transports of gifts", description: "For a direct gift with transport, each carrier confirms too.", steps: ["Receives the link with the gift.", "Confirms or refuses."] },
    ],
    confirmation: {
      order: "O-2026-002",
      rows: [["Transport date", "10/12/2026"], ["Planned storage place", "Garde-meuble Tunis"], ["Items", "1 × washing machine"]],
      steps: [
        { prompt: "The association asks you to confirm the pickup of this order, as the carrier.", confirmLabel: "I confirm", result: "Your confirmation has been recorded. When the items are delivered, confirm the delivery." },
        { prompt: "You confirmed this order. When the items are delivered to the storage place, confirm the delivery below.", confirmLabel: "I confirm the delivery", result: "The delivery of order O-2026-002 has been recorded: 1 item entered the stock." },
      ],
    },
  },
  {
    id: "beneficiary",
    name: "Beneficiary",
    kind: "secondary",
    icon: HandHeart,
    gradient: "from-violet-500 to-purple-600",
    tagline: "A person in need, or an organisation, who asks for an item and receives it as a gift.",
    access: "No account. Receives a personal link when a direct gift is recorded for them.",
    features: [
      { ref: "F3", title: "Asks for an item", description: "Phones the association: the member searches the stock while on the phone.", steps: ["Describes the need.", "The member finds an item in a few seconds."] },
      { ref: "F2.8", title: "Receives a direct gift", description: "The member records the gift: requester, beneficiary, dates and an optional transport.", steps: ["The item is reserved for them.", "A shuttle sheet is printed for the delivery."] },
      { ref: "F2.12", title: "Confirms the receipt", description: "The gift becomes final only when the beneficiary confirms; otherwise the item comes back to the stock after 7 days.", steps: ["Opens the link.", "Confirms that the item was received, or refuses with a reason."] },
    ],
    confirmation: {
      order: "Redistribution #5",
      rows: [["Destination", "Direct gift"], ["Item", "REF-0005 · children jackets"], ["Date", "07/12/2026"]],
      steps: [{ prompt: "The association asks you to confirm that you received this item, as the beneficiary.", confirmLabel: "I confirm", result: "Your confirmation of redistribution #5 has been recorded." }],
    },
  },
  {
    id: "depot-vente",
    name: "Dépôt-vente",
    kind: "secondary",
    icon: Store,
    gradient: "from-indigo-500 to-violet-600",
    tagline: "A consignment shop that sells items for the association and pays the amount back.",
    access: "No account. A personal link for the deposit, then the sale on the same link.",
    features: [
      { ref: "F2.7", title: "Confirms the deposit", description: "The item is left at the shop. It still appears in the search as 'can be taken back'.", steps: ["Opens the link.", "Confirms the deposit, or refuses with a reason."] },
      { ref: "F2.7", title: "Confirms the sale and the amount", description: "When the item is sold, the shop enters the sale date and the amount paid back: the departure becomes final.", steps: ["Opens the same link again.", "Enters the sale date and the amount.", "Confirms the sale."] },
      { ref: "F2.13", title: "Gives an unsold item back", description: "The association may take back an unsold item for a person who needs it.", steps: ["The member takes it back.", "The move is written in the item history."] },
    ],
    confirmation: {
      order: "Redistribution #6",
      rows: [["Destination", "Dépôt-vente Carthage"], ["Item", "REF-0003 · kitchen chair"], ["Estimated amount", "40.000 DT"]],
      steps: [
        { prompt: "The association asks you to confirm the deposit of this item, as the dépôt-vente.", confirmLabel: "I confirm", result: "Your confirmation has been recorded. When the item is sold, confirm the sale on this link." },
        { prompt: "When the item is sold, confirm the sale and the amount paid back to the association below.", confirmLabel: "I confirm the sale", inputs: [{ name: "date", label: "Sale date", type: "date" }, { name: "amount", label: "Amount paid back (DT)", type: "number" }], result: "The sale of redistribution #6 and the amount paid back have been recorded." },
      ],
    },
  },
  {
    id: "buyer",
    name: "Buyer",
    kind: "secondary",
    icon: ShoppingBag,
    gradient: "from-purple-500 to-indigo-600",
    tagline: "Buys an item at the association's bi-annual sale.",
    access: "No account. Receives a personal link after the purchase.",
    features: [
      { ref: "F2.6", title: "Buys at the bi-annual sale", description: "The member records the estimated and obtained amounts and the buyer's name and phone.", steps: ["Chooses an item at the sale.", "The member records the sale."] },
      { ref: "F2.12", title: "Confirms the purchase", description: "Confirms the purchase and the amount paid: the sale is verified by both sides.", steps: ["Opens the link.", "Confirms, or refuses with a reason."] },
    ],
    confirmation: {
      order: "Redistribution #7",
      rows: [["Destination", "Bi-annual sale"], ["Item", "REF-0002 · kitchen chair"], ["Amount paid", "25.000 DT"]],
      steps: [{ prompt: "The association asks you to confirm your purchase and the amount paid, as the buyer.", confirmLabel: "I confirm", result: "Your confirmation of redistribution #7 has been recorded." }],
    },
  },
];

export const actorById = (id: string) => actors.find((a) => a.id === id);

export const modules = [
  { icon: Package, name: "Offers", text: "Record offers with 1 to n lines, accept or refuse them, send the confirmation links, print the sheets.", path: "/offers/" },
  { icon: Package, name: "Stock", text: "See the stock by place, each item with its unique reference and full history, move it, take it back.", path: "/stock/" },
  { icon: Search, name: "Search", text: "Find an item by category, keywords or properties while the person is on the phone.", path: "/search/" },
  { icon: HandHeart, name: "Redistributions", text: "Garde-meuble, bi-annual sale, dépôt-vente or direct gift, confirmed by the receiving party.", path: "/redistributions/" },
  { icon: ChartColumn, name: "Statistics", text: "Yearly figures by category and destination, with charts, printable as PDF.", path: "/statistics/" },
  { icon: Settings, name: "Administration", text: "Accounts, reference data, nightly backups, restore and the annual report.", path: "/administration/" },
];

export const stages = [
  { id: "in-progress", label: "In progress", actor: "Member", text: "A member records the offer: the donor and its lines.", next: ["awaiting", "refused"] },
  { id: "awaiting", label: "Awaiting confirmation", actor: "Member", text: "The member says Yes: personal links go to the donor and each carrier, valid 7 days.", next: ["confirmed", "in-progress", "expired"] },
  { id: "confirmed", label: "Confirmed", actor: "Donor + carriers", text: "Every party confirmed: the double verification is complete.", next: ["received"] },
  { id: "received", label: "Received", actor: "Carrier", text: "The carrier confirms the delivery: one item per unit enters the stock with its own reference.", next: [] },
  { id: "refused", label: "Refused", actor: "Member", text: "The member refuses the offer. It is kept for the statistics.", next: [] },
  { id: "expired", label: "Expired", actor: "Daily job", text: "7 days without every answer: it leaves the lists but stays for the statistics and the history.", next: [] },
];

export const problems = [
  { title: "Is it in stock?", text: "With paper sheets, nobody could answer a phone request quickly." },
  { title: "What happened to it?", text: "The path of a donated item and the date of each step were lost." },
  { title: "How was the year?", text: "Offers received and accepted were never counted." },
];

export const guarantees = [
  { icon: ShieldCheck, title: "Double verification", text: "No order is accepted on one side only: the member and the party concerned both confirm." },
  { icon: Package, title: "Unique references", text: "One item per unit, each with its own reference, created only when it really arrives." },
  { icon: Users, title: "Full traceability", text: "Every action and confirmation is in the item history, with who and when, never deleted." },
];

export const accounts = [
  { role: "Administrator", username: "admin", password: "demo-password-1" },
  { role: "Member", username: "member", password: "demo-password-1" },
];
