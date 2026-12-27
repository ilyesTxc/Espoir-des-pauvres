import { Link, useParams } from "react-router";
import { useApi } from "../../api/hooks";
import type { RedistributionDetail as Redistribution } from "../../api/types";
import { DownloadLink } from "../../components/ui/Button";
import { ConfirmationTable } from "../../components/ui/ConfirmationTable";
import { Badge, QueryView } from "../../components/ui/feedback";
import { Card, Facts, PageHeader } from "../../components/ui/layout";
import { formatDate, formatDateTime } from "../../lib/format";
import { useAnswerToasts } from "../../lib/useAnswerToasts";
import { usePoll } from "../../api/usePoll";

function Sheet({ data }: { data: Redistribution }) {
  usePoll(`redistributions/${data.id}/`);
  useAnswerToasts(data.confirmations);
  return (
    <>
      <PageHeader title={data.label}>
        <DownloadLink href={data.pdf_url}>Shuttle sheet (PDF)</DownloadLink>
      </PageHeader>
      <p>
        <Badge status={data.status} />
      </p>
      {data.waiting && <p>Waiting for the answers: the links expire on {formatDateTime(data.expires_at)}.</p>}
      {data.at_shop && <p>The item is at the dépôt-vente: it can be taken back from its sheet.</p>}
      <Card title="Redistribution">
        <Facts
          items={[
            ["Destination", data.destination.label],
            ["Date", formatDate(data.date)],
            ["Item", <Link className="link" to={`/app/stock/items/${data.item.reference}`}>{data.item.reference}</Link>],
            ["Description", data.item.description],
            ["State of the item", <Badge status={data.item.status} />],
            ...data.facts.map((fact): [string, string | null] => [fact.label, fact.type === "date" ? formatDate(fact.value) : fact.value]),
          ]}
        />
      </Card>
      <Card title="Confirmations">
        <ConfirmationTable caption="Confirmations" rows={data.confirmations} />
      </Card>
    </>
  );
}

export function RedistributionDetail() {
  const { id = "" } = useParams();
  const sheet = useApi<Redistribution>(`redistributions/${encodeURIComponent(id)}/`);
  return (
    <QueryView query={sheet}>
      {(data) => <Sheet key={data.id} data={data} />}
    </QueryView>
  );
}
