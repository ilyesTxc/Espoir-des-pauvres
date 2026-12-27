import { Link } from "react-router";
import type { ItemRow } from "../../api/types";
import type { Next } from "./feedback";
import { DataTable, type Column } from "./DataTable";
import { Badge } from "./feedback";

const REFERENCE: Column<ItemRow> = { header: "Reference", cell: (i) => <Link className="link" to={`/app/stock/items/${i.reference}`}>{i.reference}</Link> };

interface Props {
  caption: string;
  rows: ItemRow[];
  empty: string;
  next: Next;
  withPlace?: boolean;
}

/** Items of the stock or of a search. */
export function ItemTable({ caption, rows, empty, next, withPlace = false }: Props) {
  const columns: Column<ItemRow>[] = [
    REFERENCE,
    { header: "Category", cell: (i) => i.category },
    { header: "Description", cell: (i) => i.description },
    ...(withPlace ? [{ header: "Place", cell: (i: ItemRow) => i.place }] : []),
    { header: "Status", cell: (i) => <Badge status={i.status} /> },
  ];
  return <DataTable caption={caption} columns={columns} rows={rows} rowKey={(i) => i.reference} empty={empty} next={next} />;
}
