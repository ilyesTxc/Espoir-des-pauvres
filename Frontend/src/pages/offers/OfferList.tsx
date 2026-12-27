import { Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { useApi } from "../../api/hooks";
import type { OfferList as Offers, OfferRow } from "../../api/types";
import { Button, ButtonLink } from "../../components/ui/Button";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { Badge, QueryView } from "../../components/ui/feedback";
import { Select, TextField } from "../../components/ui/fields";
import { PageHeader } from "../../components/ui/layout";
import { Pagination } from "../../components/ui/Pagination";
import { formatDate } from "../../lib/format";

const COLUMNS: Column<OfferRow>[] = [
  { header: "Reference", cell: (o) => <Link className="link" to={`/app/offers/${o.reference}`}>{o.reference}</Link> },
  { header: "Date", cell: (o) => formatDate(o.reception_date) },
  { header: "Donor", cell: (o) => o.donor },
  { header: "Status", cell: (o) => <Badge status={o.status} /> },
];

export function OfferList() {
  const [params, setParams] = useSearchParams();
  const offers = useApi<Offers>(`offers/?${params}`);
  const [words, setWords] = useState(params.get("q") ?? "");

  // A new filter starts at the first page.
  const filter = (name: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(name, value);
    else next.delete(name);
    next.delete("page");
    setParams(next);
  };
  const search = (event: FormEvent) => {
    event.preventDefault();
    filter("q", words.trim());
  };

  return (
    <>
      <PageHeader title="Offers">
        <ButtonLink to="/app/offers/new" variant="primary">
          <Plus aria-hidden className="size-4" /> New offer
        </ButtonLink>
      </PageHeader>
      <QueryView query={offers}>
        {(data) => (
          <>
            <div className="flex flex-wrap items-end gap-3">
              <Select label="Show" options={data.filters} value={data.filter} onChange={(e) => filter("status", e.target.value)} />
              <form role="search" onSubmit={search} className="flex flex-wrap items-end gap-2">
                <TextField label="Reference or donor" type="search" value={words} onChange={(e) => setWords(e.target.value)} />
                <Button type="submit">Search</Button>
              </form>
            </div>
            <DataTable caption="Offers" columns={COLUMNS} rows={data.results} rowKey={(o) => o.reference} next={data.filter === "to-process" ? { label: "Record a new offer", to: "/app/offers/new" } : { label: "Show the offers to process", to: "/app/offers" }} empty={data.filter === "to-process" ? "No offer to process. Refused, expired and received offers stay in the database for the statistics: choose another filter to see them." : "No offer."} />
            <Pagination page={data.page} pages={data.pages} count={data.count} />
          </>
        )}
      </QueryView>
    </>
  );
}
