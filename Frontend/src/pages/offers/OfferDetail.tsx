import { Pencil } from "lucide-react";
import { Link, useParams } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { OfferDetail as Offer } from "../../api/types";
import { Button, ButtonLink, DownloadLink } from "../../components/ui/Button";
import { ConfirmationTable } from "../../components/ui/ConfirmationTable";
import { DataTable } from "../../components/ui/DataTable";
import { Badge, FormError, QueryView } from "../../components/ui/feedback";
import { Card, Facts, PageHeader } from "../../components/ui/layout";
import { formatDate } from "../../lib/format";
import { useAnswerToasts } from "../../lib/useAnswerToasts";
import { usePoll } from "../../api/usePoll";
import { Decision } from "./Decision";
import { Lines } from "./LineEditor";

function Receipt({ offer }: { offer: Offer }) {
  const receive = useSubmit({ path: `offers/${offer.reference}/receipt/` });
  return (
    <Card title="Receipt">
      <p>The donor brings the items: confirm once they are at the storage place.</p>
      <FormError error={receive.error} />
      <Button variant="primary" className="self-start" pending={receive.pending} onClick={() => receive.submit()}>
        Confirm receipt
      </Button>
    </Card>
  );
}

function Sheet({ offer }: { offer: Offer }) {
  usePoll(`offers/${encodeURIComponent(offer.reference)}/`);
  useAnswerToasts(offer.confirmations);
  return (
    <>
      <PageHeader title={`Offer ${offer.reference}`}>
        {offer.can_correct && (
          <ButtonLink to={`/app/offers/${offer.reference}/edit`}>
            <Pencil aria-hidden className="size-4" /> Edit the offer
          </ButtonLink>
        )}
        {offer.documents.map((document) => (
          <DownloadLink key={document.url} href={document.url}>
            {document.label}
          </DownloadLink>
        ))}
      </PageHeader>
      <p>
        <Badge status={offer.status} />
      </p>
      <Card title="Offer">
        <Facts
          items={[
            ["Date of the offer", formatDate(offer.reception_date)],
            ["Acceptance date", formatDate(offer.acceptance_date)],
            ["Donor", offer.donor.name],
            ["Phone", offer.donor.phone],
            ["Email", offer.donor.email],
            ["Address", offer.donor.address],
            ["Transport needed", offer.transport_needed ? "Yes" : "No"],
            ["Planned storage place", offer.planned_location?.name],
            ["Transport date", formatDate(offer.transport?.date ?? null)],
            ["Carriers", offer.transport?.carriers.join(", ")],
            ["Vehicles", offer.transport?.vehicles.join(", ")],
          ]}
        />
      </Card>
      <Lines offer={offer} />
      {offer.can_decide && <Decision offer={offer} />}
      {offer.can_receive && <Receipt offer={offer} />}
      <Card title="Confirmations">
        <ConfirmationTable caption="Confirmations of the current round" rows={offer.confirmations} />
      </Card>
      {offer.history.length > offer.confirmations.length && (
        <Card title="History">
          <ConfirmationTable caption="Every confirmation asked for this offer" rows={offer.history} />
        </Card>
      )}
      {offer.items.length > 0 && (
        <Card title="Items">
          <DataTable
            caption="Items of this offer"
            rows={offer.items}
            rowKey={(item) => item.reference}
            empty="No item."
            next={{ label: "See the stock", to: "/app/stock" }}
            columns={[
              { header: "Reference", cell: (i) => <Link className="link" to={`/app/stock/items/${i.reference}`}>{i.reference}</Link> },
              { header: "Description", cell: (i) => i.description },
              { header: "Place", cell: (i) => i.place },
              { header: "Status", cell: (i) => <Badge status={i.status} /> },
            ]}
          />
        </Card>
      )}
    </>
  );
}

export function OfferDetail() {
  const { reference = "" } = useParams();
  const offer = useApi<Offer>(`offers/${encodeURIComponent(reference)}/`);
  return <QueryView query={offer}>{(data) => <Sheet key={data.reference} offer={data} />}</QueryView>;
}
