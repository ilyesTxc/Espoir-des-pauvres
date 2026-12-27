import { Link, useSearchParams } from "react-router";
import { useApi } from "../../api/hooks";
import type { Page, RedistributionRow } from "../../api/types";
import { Button, ButtonLink } from "../../components/ui/Button";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { Badge, QueryView } from "../../components/ui/feedback";
import { PageHeader } from "../../components/ui/layout";
import { Pagination } from "../../components/ui/Pagination";
import { formatDate } from "../../lib/format";

const COLUMNS: Column<RedistributionRow>[] = [
  { header: "Redistribution", cell: (r) => <Link className="link" to={`/app/redistributions/${r.id}`}>{r.label}</Link> },
  { header: "Date", cell: (r) => formatDate(r.date) },
  { header: "Destination", cell: (r) => r.destination.label },
  { header: "Item", cell: (r) => <Link className="link" to={`/app/stock/items/${r.item.reference}`}>{r.item.reference}</Link> },
  { header: "Status", cell: (r) => <Badge status={r.status} /> },
];

export function RedistributionList() {
  const [params, setParams] = useSearchParams();
  const waiting = params.get("status") === "AWAITING_CONFIRMATION";
  const list = useApi<Page<RedistributionRow>>(`redistributions/?${params}`);
  return (
    <>
      <PageHeader title="Redistributions">
        <ButtonLink to="/app/search">Choose an item to redistribute</ButtonLink>
      </PageHeader>
      {waiting && (
        <p className="flex flex-wrap items-center gap-3">
          Only those waiting for confirmation.
          <Button onClick={() => setParams({})}>Show all</Button>
        </p>
      )}
      <QueryView query={list}>
        {(data) => (
          <>
            <DataTable caption="Redistributions" columns={COLUMNS} rows={data.results} rowKey={(r) => r.id} empty="No redistribution." next={{ label: "Choose an item to redistribute", to: "/app/search" }} />
            <Pagination page={data.page} pages={data.pages} count={data.count} />
          </>
        )}
      </QueryView>
    </>
  );
}
