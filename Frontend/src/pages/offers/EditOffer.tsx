import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { OfferDetail } from "../../api/types";
import { Button, ButtonLink } from "../../components/ui/Button";
import { ErrorBanner, FormError, QueryView } from "../../components/ui/feedback";
import { Checkbox, TextField } from "../../components/ui/fields";
import { Card, PageHeader } from "../../components/ui/layout";
import { DonorFields, type Donor } from "./DonorFields";

type Body = Donor & { reception_date: string; transport_needed: boolean };

function EditForm({ offer }: { offer: OfferDetail }) {
  const navigate = useNavigate();
  const back = `/app/offers/${offer.reference}`;
  const [values, setValues] = useState<Body>({
    ...offer.donor,
    reception_date: offer.reception_date,
    transport_needed: offer.transport_needed,
  });
  const save = useSubmit<Body>({ path: `offers/${offer.reference}/`, method: "PUT", onSuccess: () => navigate(back) });
  const send = (event: FormEvent) => {
    event.preventDefault();
    save.submit(values);
  };
  return (
    <form onSubmit={send} className="flex flex-col gap-6" noValidate>
      <FormError error={save.error} />
      <Card title="Donor">
        <DonorFields value={values} onChange={(donor) => setValues({ ...values, ...donor })} errors={(name) => save.fields[name]} />
        <div className="max-w-xs">
          <TextField label="Date of the offer" type="date" value={values.reception_date} onChange={(e) => setValues({ ...values, reception_date: e.target.value })} errors={save.fields.reception_date} />
        </div>
        <Checkbox label="Transport needed (otherwise the donor brings the items)" checked={values.transport_needed} onChange={(e) => setValues({ ...values, transport_needed: e.target.checked })} />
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
        {(data) => (data.can_correct ? <EditForm offer={data} /> : <ErrorBanner message="This offer can no longer be corrected." />)}
      </QueryView>
    </>
  );
}
