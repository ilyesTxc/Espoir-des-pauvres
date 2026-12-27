import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { ItemDetail, Lookups } from "../../api/types";
import { Button, ButtonLink, DownloadLink } from "../../components/ui/Button";
import { Badge, FormError, QueryView } from "../../components/ui/feedback";
import { Select } from "../../components/ui/fields";
import { Card, Facts, PageHeader } from "../../components/ui/layout";
import { formatDate, formatDateTime } from "../../lib/format";

interface MoveProps {
  path: string;
  title: string;
  label: string;
  button: string;
  empty: string;
}

/** Change of place, or return from a dépôt-vente: both choose a garde-meuble. */
function PlaceForm({ path, title, label, button, empty }: MoveProps) {
  const lookups = useApi<Lookups>("lookups/");
  const [location, setLocation] = useState("");
  const move = useSubmit<{ location: string }>({ path, onSuccess: () => setLocation("") });
  const send = (event: FormEvent) => {
    event.preventDefault();
    move.submit({ location });
  };
  return (
    <Card title={title}>
      <FormError error={move.error} />
      <form onSubmit={send} className="flex flex-wrap items-end gap-3" noValidate>
        <div className="min-w-64">
          <Select
            label={label}
            empty={empty}
            options={(lookups.data?.places ?? []).map((p) => ({ value: p.id, label: p.name }))}
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            errors={move.fields.location}
          />
        </div>
        <Button type="submit" variant="primary" pending={move.pending}>
          {button}
        </Button>
      </form>
    </Card>
  );
}

function History({ events }: { events: ItemDetail["history"] }) {
  if (events.length === 0) return <p className="text-muted">Nothing happened to this item since it entered the stock.</p>;
  return (
    <ol className="flex flex-col border-l-2 border-control pl-5">
      {events.map((event) => (
        <li key={event.id} className="relative pb-5 last:pb-0">
          <span aria-hidden className="absolute top-1.5 -left-[1.69rem] size-3 rounded-full border-2 border-surface bg-primary" />
          <p className="font-semibold">{event.type}</p>
          <p>{event.description}</p>
          <p className="text-muted">
            <time dateTime={event.date_time}>{formatDateTime(event.date_time)}</time>
            {event.by && ` · ${event.by}`}
          </p>
        </li>
      ))}
    </ol>
  );
}

export function Item() {
  const { reference = "" } = useParams();
  const item = useApi<ItemDetail>(`items/${encodeURIComponent(reference)}/`);
  return (
    <QueryView query={item}>
      {(data) => (
        <>
          <PageHeader title={`Item ${data.reference}`}>
            {data.can_redistribute && (
              <ButtonLink to={`/app/redistributions/new/${data.reference}`} variant="primary">
                Redistribute
              </ButtonLink>
            )}
            <DownloadLink href={data.pdf_url}>Item sheet (PDF)</DownloadLink>
          </PageHeader>
          <p>
            <Badge status={data.status} />
          </p>
          <Card title="Item">
            <Facts
              items={[
                ["Category", data.category],
                ["Description", data.description],
                ...Object.entries(data.properties).map(([name, value]): [string, string] => [name, String(value)]),
                ["Place", data.place],
                ["Entry date", formatDate(data.entry_date)],
                ["Offer", <Link className="link" to={`/app/offers/${data.offer}`}>{data.offer}</Link>],
              ]}
            />
          </Card>
          {data.can_move && <PlaceForm path={`items/${data.reference}/place/`} title="Change of place" label="New place" button="Change the place" empty="Choose…" />}
          {data.can_take_back && (
            <PlaceForm path={`items/${data.reference}/take-back/`} title="Take back from the dépôt-vente" label="Garde-meuble to go back to" button="Take the item back" empty="The only garde-meuble" />
          )}
          <Card title="History">
            <History events={data.history} />
          </Card>
        </>
      )}
    </QueryView>
  );
}
