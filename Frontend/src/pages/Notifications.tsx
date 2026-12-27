import { useSearchParams } from "react-router";
import { useApi } from "../api/hooks";
import { useMarkRead } from "../api/useMarkRead";
import type { Notice, Notifications as Panel } from "../api/types";
import { Button } from "../components/ui/Button";
import { DataTable } from "../components/ui/DataTable";
import { EmptyState, QueryView } from "../components/ui/feedback";
import { Card, PageHeader } from "../components/ui/layout";
import { Pagination } from "../components/ui/Pagination";
import { formatDateTime } from "../lib/format";

function Notices({ notices }: { notices: Notice[] }) {
  const read = useMarkRead();
  if (notices.length === 0) return <EmptyState next={{ label: "Back to the dashboard", to: "/app/dashboard" }}>No notification.</EmptyState>;
  return (
    <>
      <ul className="list-enter flex flex-col gap-3">
        {notices.map((notice) => (
          <li key={notice.id} className={`flex flex-col gap-1 rounded-lg border p-3 ${notice.read ? "border-line" : "border-primary border-l-4"}`}>
            <p>
              <strong>{notice.title}</strong>
              {!notice.read && <span className="ml-2 badge badge-info">Unread</span>}
            </p>
            <p className="break-words">{notice.message}</p>
            <p className="text-muted">
              <time dateTime={notice.created_at}>{formatDateTime(notice.created_at)}</time>
            </p>
            {!notice.read && (
              <Button className="self-start" onClick={() => read.mutate(notice.id)} aria-label={`Mark as read: ${notice.title}`}>
                Mark as read
              </Button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

export function Notifications() {
  const [params] = useSearchParams();
  const panel = useApi<Panel>(`notifications/?${params}`);
  const readAll = useMarkRead();
  return (
    <>
      <PageHeader title="Notifications" />
      <QueryView query={panel}>
        {(data) => (
          <>
            <Card title="Links to pass on">
              <p className="text-muted">These parties have no email address, or their email could not be sent: give them their personal link (by phone or SMS) before it expires.</p>
              <DataTable
                caption="Links to pass on"
                rows={data.pending}
                rowKey={(n) => n.id}
                empty="No link to pass on."
                next={{ label: "See the offers to process", to: "/app/offers" }}
                columns={[
                  { header: "Name", cell: (n) => n.party },
                  { header: "Notice", cell: (n) => n.title },
                  { header: "Expires on", cell: (n) => formatDateTime(n.expires_at) },
                  { header: "Link", cell: (n) => <code className="break-all">{n.link}</code> },
                ]}
              />
            </Card>
            <Card title="Notices">
              {data.unread > 0 && (
                <Button className="self-start" onClick={() => readAll.mutate(null)}>
                  Mark all as read
                </Button>
              )}
              <Notices notices={data.results} />
              <Pagination page={data.page} pages={data.pages} count={data.count} />
            </Card>
          </>
        )}
      </QueryView>
    </>
  );
}
