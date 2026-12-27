import { useNavigate, useParams } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { OfferDetail } from "../../api/types";
import { Button, ButtonLink } from "../../components/ui/Button";
import { ErrorBanner, FormError, QueryView, Skeleton } from "../../components/ui/feedback";
import { Checkbox, TextField } from "../../components/ui/fields";
import { Card, PageHeader } from "../../components/ui/layout";
import { ReloadOnConflict } from "../../components/ui/ReloadOnConflict";
import { DonorFields, type Donor } from "./DonorFields";
import { useFields } from "../../lib/useFields";

type Body = Donor & { reception_date: string; transport_needed: boolean; version: number };

function EditForm({ offer }: { offer: OfferDetail }) {
  const navigate = useNavigate();
  const back = `/app/offers/${offer.reference}`;
  const form = useFields<Body>({
    ...offer.donor,
    reception_date: offer.reception_date,
    transport_needed: offer.transport_needed,
    version: offer.version,
  });
  const save = useSubmit<Body>({ path: `offers/${offer.reference}/`, method: "PUT", onSuccess: () => navigate(back) });
  return (
    <form onSubmit={form.onSubmit(save.submit)} className="flex flex-col gap-6" noValidate>
      <FormError error={save.error} />
      <ReloadOnConflict error={save.error} />
      <Card title="Donor">
        <DonorFields value={form.values} onChange={(donor) => (Object.keys(donor) as (keyof Donor)[]).forEach((name) => form.set(name, donor[name]))} errors={(name) => save.fields[name]} />
        <div className="max-w-xs">
          <TextField label="Date of the offer" type="date" {...form.bind("reception_date")} errors={save.fields.reception_date} />
        </div>
        <Checkbox label="Transport needed (otherwise the donor brings the items)" checked={form.values.transport_needed} onChange={(e) => form.set("transport_needed", e.target.checked)} />
      </Card>
      <div className="flex flex-wrap gap-3">
        <Button type="submit" variant="primary" pending={save.pending}>
          Save the changes
        </Button>
        <ButtonLink to={back}>Cancel</ButtonLink>
      </div>
    </form>
  );
}

export function EditOffer() {
  const { reference = "" } = useParams();
  const offer = useApi<OfferDetail>(`offers/${encodeURIComponent(reference)}/`);
  return (
    <>
      <PageHeader title={`Edit offer ${reference}`} />
      <QueryView query={offer}>
        {(data) => {
          // The form takes the version it corrects: never from an earlier visit's cache.
          if (!offer.isFetchedAfterMount) return <Skeleton />;
          return data.can_correct ? <EditForm offer={data} /> : <ErrorBanner message="This offer can no longer be corrected." />;
        }}
      </QueryView>
    </>
  );
}
