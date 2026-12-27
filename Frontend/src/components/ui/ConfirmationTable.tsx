import type { Confirmation } from "../../api/types";
import { formatDateTime } from "../../lib/format";
import { DataTable, type Column } from "./DataTable";
import { Badge } from "./feedback";

const COLUMNS: Column<Confirmation>[] = [
  { header: "Round", cell: (c) => c.round, numeric: true },
  { header: "Party", cell: (c) => `${c.party}: ${c.name}` },
  { header: "Status", cell: (c) => <Badge status={c.status} /> },
  { header: "Sent", cell: (c) => formatDateTime(c.sent_at) },
  { header: "Answered", cell: (c) => formatDateTime(c.answered_at) },
  { header: "Expires", cell: (c) => formatDateTime(c.expires_at) },
  { header: "Reason for refusal", cell: (c) => c.reason || "—" },
];

/** The answers asked from the parties of an order (offer or redistribution). */
export function ConfirmationTable({ caption, rows }: { caption: string; rows: Confirmation[] }) {
  return <DataTable caption={caption} columns={COLUMNS} rows={rows} rowKey={(c) => c.id} empty="No confirmation asked yet." next={{ label: "See the offers to process", to: "/app/offers" }} />;
}
