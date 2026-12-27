/** Answers of the API as the tests mock them. */
import type { Lookups, OfferDetail, Status } from "../api/types";

export const status = (value: string, label: string, tone: Status["tone"]): Status => ({ value, label, tone });

export const page = <T,>(results: T[], extra: object = {}) => ({ results, page: 1, pages: 1, count: results.length, page_size: 50, ...extra });

export const lookups: Lookups = {
  categories: [{ id: 1, name: "Furniture" }],
  places: [{ id: 2, name: "Garde-meuble Tunis" }],
  storage_places: [{ id: 2, name: "Garde-meuble Tunis" }, { id: 5, name: "Dépôt-vente Carthage" }],
  item_statuses: [{ value: "IN_STOCK", label: "In stock" }, { value: "RESERVED", label: "Reserved" }],
  carriers: [{ id: 3, name: "Ali Carrier" }],
  vehicles: [{ id: 4, name: "123 TUN 4567" }],
  shops: [{ id: 5, name: "Dépôt-vente Carthage" }],
  beneficiaries: [{ id: 6, name: "Sana Family" }],
  requesters: [{ id: 7, name: "Local School" }],
};

export const offer: OfferDetail = {
  version: 1,
  reference: "O-2026-001",
  status: status("IN_PROGRESS", "In progress", "info"),
  reception_date: "2026-03-02",
  acceptance_date: null,
  donor: { name: "Leila", phone: "22 222 222", email: "leila@example.tn", address: "" },
  transport_needed: true,
  transport: null,
  planned_location: null,
  lines: [
    { id: 9, version: 1, category: { id: 1, name: "Furniture" }, nature: "chair", quantity: 4, description: "", properties: {}, properties_text: "" },
  ],
  confirmations: [],
  history: [],
  items: [],
  can_decide: true,
  can_receive: false,
  can_correct: true,
  documents: [{ label: "Print as PDF", url: "/api/offers/O-2026-001/pdf/tracking/" }],
};

export const item = {
  reference: "REF-0001",
  category: "Furniture",
  description: "oak table",
  place: "Garde-meuble Tunis",
  status: status("IN_STOCK", "In stock", "success"),
};

export const itemDetail = {
  ...item,
  entry_date: "2026-03-02",
  offer: "O-2026-001",
  properties: { width: 1.2 },
  history: [{ id: 1, date_time: "2026-03-05T10:30:00+01:00", kind: "MOVED", type: "Change of place", description: "From A to B", by: "Sami", confirmation: null }],
  can_move: true,
  can_redistribute: true,
  can_take_back: false,
  pdf_url: "/api/items/REF-0001/pdf/",
};
