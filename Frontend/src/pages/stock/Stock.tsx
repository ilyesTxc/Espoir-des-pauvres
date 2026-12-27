import { Link, useSearchParams } from "react-router";
import { useApi } from "../../api/hooks";
import type { Stock as StockPage } from "../../api/types";
import { DownloadLink } from "../../components/ui/Button";
import { EmptyState, QueryView } from "../../components/ui/feedback";
import { ItemTable } from "../../components/ui/ItemTable";
import { Card, PageHeader } from "../../components/ui/layout";
import { Pagination } from "../../components/ui/Pagination";

export function Stock() {
  const [params] = useSearchParams();
  const stock = useApi<StockPage>(`stock/?${params}`);
  return (
    <>
      <PageHeader title="Stock by place">
        <DownloadLink href="/api/stock/pdf/">Print the whole stock (PDF)</DownloadLink>
      </PageHeader>
      <QueryView query={stock}>
        {(data) => (
          <>
            {data.places.length === 0 && <EmptyState next={{ label: "See the offers to process", to: "/app/offers" }}>No storage place recorded yet.</EmptyState>}
            {data.places.map((place) => (
              <Card key={place.id} title={`${place.name} (${place.count})`}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-muted">{place.kind}</p>
                  <DownloadLink href={place.pdf_url}>Print {place.name} (PDF)</DownloadLink>
                </div>
                {place.shown ? (
                  <ItemTable caption={`Items at ${place.name}`} rows={place.items} empty="No item at this place." next={{ label: "See the offers to process", to: "/app/offers" }} />
                ) : place.count === 0 ? (
                  <p className="text-muted">No item at this place.</p>
                ) : (
                  <Link className="link" to={`?page=${place.first_page}`}>
                    Show its items (page {place.first_page})
                  </Link>
                )}
              </Card>
            ))}
            <Pagination page={data.page} pages={data.pages} count={data.count} />
          </>
        )}
      </QueryView>
    </>
  );
}
