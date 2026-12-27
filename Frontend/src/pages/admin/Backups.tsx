import { useState } from "react";
import { useSearchParams } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { Backup, Page } from "../../api/types";
import { Button, DownloadLink } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { DataTable } from "../../components/ui/DataTable";
import { FormError, QueryView } from "../../components/ui/feedback";
import { Checkbox } from "../../components/ui/fields";
import { PageHeader } from "../../components/ui/layout";
import { Pagination } from "../../components/ui/Pagination";
import { formatDateTime } from "../../lib/format";
import { AdminNav } from "./AdminNav";

export function Backups() {
  const [params] = useSearchParams();
  const backups = useApi<Page<Backup>>(`administration/backups/?${params}`);
  const create = useSubmit({ path: "administration/backups/" });
  const [restoring, setRestoring] = useState<Backup | null>(null);
  const [agreed, setAgreed] = useState(false);
  const restore = useSubmit<{ id: number; confirm: boolean }>({
    path: (body) => `administration/backups/${body.id}/restore/`,
    onSuccess: () => setRestoring(null), // every session ends: the login page follows
  });
  return (
    <>
      <PageHeader title="Backup and restore">
        <Button variant="primary" pending={create.pending} onClick={() => create.submit()}>
          Back up now
        </Button>
      </PageHeader>
      <AdminNav />
      <FormError error={create.error} />
      <QueryView query={backups}>
        {(data) => (
          <>
            <DataTable
              caption="Backups"
              rows={data.results}
              rowKey={(b) => b.id}
              empty="No backup yet."
              next={{ label: "Print the annual report", to: "/app/administration/annual-report" }}
              columns={[
                { header: "Date", cell: (b) => formatDateTime(b.created_at) },
                { header: "Kind", cell: (b) => b.kind },
                {
                  header: "Actions",
                  cell: (b) => (
                    <div className="flex flex-wrap gap-2">
                      <DownloadLink href={`/api/administration/backups/${b.id}/download/`}>Download</DownloadLink>
                      <Button
                        variant="danger"
                        aria-label={`Restore the backup of ${formatDateTime(b.created_at)}`}
                        onClick={() => {
                          setAgreed(false);
                          setRestoring(b);
                        }}
                      >
                        Restore
                      </Button>
                    </div>
                  ),
                },
              ]}
            />
            <Pagination page={data.page} pages={data.pages} count={data.count} />
          </>
        )}
      </QueryView>
      <ConfirmDialog
        open={restoring !== null}
        title={`Restore the backup of ${formatDateTime(restoring?.created_at ?? null)}?`}
        confirmLabel="Restore"
        pending={restore.pending}
        error={restore.error}
        onConfirm={() => restoring && restore.submit({ id: restoring.id, confirm: agreed })}
        onClose={() => {
          setRestoring(null);
          restore.reset();
        }}
      >
        <Checkbox
          label="I confirm: all the current data will be replaced by the data of this backup."
          checked={agreed}
          onChange={(e) => setAgreed(e.target.checked)}
          errors={restore.fields.confirm}
        />
      </ConfirmDialog>
    </>
  );
}
