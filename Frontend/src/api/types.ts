/** The JSON of the API (Backend/app/api/serializers.py and the modules beside it). */

export type Tone = "info" | "success" | "warning" | "danger" | "accent" | "neutral";

export interface Status {
  value: string;
  label: string;
  tone: Tone;
}

export interface Page<T> {
  results: T[];
  page: number;
  pages: number;
  count: number;
  page_size: number;
}

export interface Named {
  id: number;
  name: string;
}

export interface Me {
  username: string;
  name: string;
  is_admin: boolean;
  unread: number;
}

export interface Dashboard {
  offers: number;
  redistributions: number;
  stock: number;
  unread: number;
}

export interface Monthly {
  year: number;
  months: { month: number; name: string; offers: number; redistributed: number }[];
}

/** Public: the counts of the current year. */
export interface PublicFigures {
  year: number;
  offers: number;
  redistributed: number;
}

export interface Lookups {
  categories: Named[];
  places: Named[];
  storage_places: Named[];
  item_statuses: { value: string; label: string }[];
  carriers: Named[];
  vehicles: Named[];
  shops: Named[];
  beneficiaries: Named[];
  requesters: Named[];
}

export interface OfferRow {
  reference: string;
  reception_date: string;
  donor: string;
  status: Status;
}

export interface OfferList extends Page<OfferRow> {
  filter: string;
  filters: { value: string; label: string }[];
}

export interface Line {
  id: number;
  /** Sent back with a correction: an older one is refused (409). */
  version: number;
  category: Named | null;
  nature: string;
  quantity: number;
  description: string;
  properties: Record<string, string | number>;
  properties_text: string;
}

export interface Confirmation {
  id: number;
  round: number;
  party: string;
  name: string;
  status: Status;
  sent_at: string | null;
  answered_at: string | null;
  expires_at: string | null;
  reason: string;
}

export interface OfferDetail {
  reference: string;
  version: number;
  status: Status;
  reception_date: string;
  acceptance_date: string | null;
  donor: { name: string; phone: string; email: string; address: string };
  transport_needed: boolean;
  transport: { date: string; carriers: string[]; vehicles: string[] } | null;
  planned_location: Named | null;
  lines: Line[];
  confirmations: Confirmation[];
  history: Confirmation[];
  items: { reference: string; description: string; place: string; status: Status }[];
  can_decide: boolean;
  can_receive: boolean;
  can_correct: boolean;
  documents: { label: string; url: string }[];
}

export interface ItemRow {
  reference: string;
  category: string;
  description: string;
  place: string;
  status: Status;
}

export interface Stock {
  page: number;
  pages: number;
  count: number;
  page_size: number;
  places: {
    id: number;
    name: string;
    kind: string;
    count: number;
    first_page: number;
    shown: boolean;
    items: ItemRow[];
    pdf_url: string;
  }[];
}

export interface ItemDetail extends ItemRow {
  entry_date: string;
  offer: string;
  properties: Record<string, string | number>;
  history: {
    id: number;
    date_time: string;
    kind: string;
    type: string;
    description: string;
    by: string | null;
    confirmation: Confirmation | null;
  }[];
  can_move: boolean;
  can_redistribute: boolean;
  can_take_back: boolean;
  pdf_url: string;
}

export interface RedistributionRow {
  id: number;
  label: string;
  date: string;
  destination: Status;
  item: { reference: string; description: string; status: Status };
  status: Status;
}

export interface RedistributionDetail extends RedistributionRow {
  facts: { label: string; value: string | null; type: "text" | "date" }[];
  confirmations: Confirmation[];
  waiting: boolean;
  expires_at: string | null;
  at_shop: boolean;
  pdf_url: string;
}

export interface StatisticsYears {
  years: number[];
  parts: { key: string; title: string }[];
}

export interface Statistics {
  year: number;
  sections: {
    key: string;
    title: string;
    headers: string[];
    rows: (string | number)[][];
    bars: { label: string; value: number }[];
    /** A list can be opened behind each bar (statistics/details/). */
    clickable?: boolean;
  }[];
}

export interface Behind extends Page<{ title: string; detail: string; link: string }> {
  title: string;
}

export interface Notice {
  id: number;
  title: string;
  message: string;
  link: string;
  created_at: string;
  read: boolean;
}

export interface Notifications extends Page<Notice> {
  pending: (Notice & { party: string; expires_at: string })[];
  unread: number;
}

export interface Account {
  id: number;
  username: string;
  full_name: string;
  phone: string;
  email: string;
  is_admin: boolean;
  is_active: boolean;
  last_login: string | null;
}

export interface FieldSpec {
  name: string;
  label: string;
  required: boolean;
  type: "text" | "textarea" | "select";
  choices: { value: string; label: string }[];
}

export interface ReferenceElement {
  id: number;
  label: string;
  values: Record<string, string>;
}

export interface ReferenceList extends Page<ReferenceElement> {
  title: string;
  singular: string;
  fields: FieldSpec[];
}

export interface Backup {
  id: number;
  created_at: string;
  kind: string;
}

export interface PublicConfirmation {
  step: "answer" | "delivery" | "sale";
  order: string;
  party_name: string;
  party: string;
  expires_at: string | null;
  rows: { label: string; value: string | null; type: "text" | "date" }[];
  lines: { nature: string; quantity: number; description: string }[];
}
