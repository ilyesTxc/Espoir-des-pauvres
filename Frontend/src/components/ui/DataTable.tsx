import type { ReactNode } from "react";
import { EmptyState, type Next } from "./feedback";

export interface Column<T> {
  header: string;
  cell: (row: T) => ReactNode;
  numeric?: boolean;
}

interface Props<T> {
  caption: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string | number;
  empty: string;
  /** Where to go from the empty list. */
  next: Next;
}

/** A table with a sticky header, numbers on the right and a message when there is nothing. */
export function DataTable<T>({ caption, columns, rows, rowKey, empty, next }: Props<T>) {
  if (rows.length === 0) return <EmptyState next={next}>{empty}</EmptyState>;
  return (
    <div role="region" aria-label={caption} tabIndex={0} className="max-h-[70vh] overflow-auto rounded-lg border border-line">
      <table className="w-full border-collapse text-left">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.header} scope="col" className={`sticky top-0 bg-surface-2 px-3 py-2 font-semibold ${column.numeric ? "text-right" : ""}`}>
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)} className="border-t border-line">
              {columns.map((column) => (
                <td key={column.header} className={`px-3 py-2 align-top ${column.numeric ? "text-right tabular-nums" : ""}`}>
                  {column.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
