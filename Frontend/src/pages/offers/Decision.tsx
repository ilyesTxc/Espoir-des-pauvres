import { useState, type FormEvent } from "react";
import { useApi, useSubmit } from "../../api/hooks";
import type { Lookups, OfferDetail } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { FormError } from "../../components/ui/feedback";
import { Checkbox, CheckboxGroup, Select, TextField } from "../../components/ui/fields";
import { Card } from "../../components/ui/layout";

const CHOICES = [
  { value: "ACCEPT", label: "Yes" },
  { value: "REFUSE", label: "No" },
  { value: "PENDING", label: "In progress" },
];

interface DecisionBody {
  decision: string;
  acceptance_date: string;
  planned_location: string;
  transport_needed: boolean;
  transport_date: string;
  carriers: number[];
  vehicles: number[];
}

/** Acceptance (Yes / No / In progress) and the details of an acceptance. */
export function Decision({ offer }: { offer: OfferDetail }) {
  const lookups = useApi<Lookups>("lookups/");
  const [values, setValues] = useState<DecisionBody>({
    decision: "PENDING",
    acceptance_date: "",
    planned_location: offer.planned_location ? String(offer.planned_location.id) : "",
    transport_needed: offer.transport_needed,
    transport_date: offer.transport?.date ?? "",
    carriers: [],
    vehicles: [],
  });
  const [asking, setAsking] = useState(false);
  const decide = useSubmit<DecisionBody>({
    path: `offers/${offer.reference}/decision/`,
    onSuccess: () => setAsking(false),
  });
  const set = <K extends keyof DecisionBody>(name: K, value: DecisionBody[K]) => setValues({ ...values, [name]: value });

  const send = (event: FormEvent) => {
    event.preventDefault();
    if (values.decision === "REFUSE") setAsking(true); // cannot be undone
    else decide.submit(values);
  };

  return (
    <Card title="Decision">
      {!asking && <FormError error={decide.error} />}
      <form onSubmit={send} className="flex flex-col gap-4" noValidate>
        <fieldset>
          <legend className="font-semibold">Acceptance</legend>
          <div className="flex flex-wrap gap-x-6">
            {CHOICES.map((choice) => (
              <label key={choice.value} className="flex min-h-11 items-center gap-2">
                <input type="radio" name="decision" className="size-5 accent-primary" checked={values.decision === choice.value} onChange={() => set("decision", choice.value)} />
                {choice.label}
              </label>
            ))}
          </div>
        </fieldset>
        {values.decision === "ACCEPT" && (
          <div className="flex flex-col gap-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <TextField label="Acceptance date" type="date" hint="Today if empty." value={values.acceptance_date} onChange={(e) => set("acceptance_date", e.target.value)} errors={decide.fields.acceptance_date} />
              <Select
                label="Planned storage place"
                empty="Choose…"
                options={(lookups.data?.places ?? []).map((p) => ({ value: p.id, label: p.name }))}
                value={values.planned_location}
                onChange={(e) => set("planned_location", e.target.value)}
                errors={decide.fields.planned_location}
              />
            </div>
            <Checkbox label="Transport needed" checked={values.transport_needed} onChange={(e) => set("transport_needed", e.target.checked)} />
            {values.transport_needed && (
              <>
                <div className="max-w-xs">
                  <TextField label="Transport date" type="date" value={values.transport_date} onChange={(e) => set("transport_date", e.target.value)} errors={decide.fields.transport_date} />
                </div>
                <CheckboxGroup label="Carriers" options={lookups.data?.carriers ?? []} value={values.carriers} onChange={(v) => set("carriers", v)} errors={decide.fields.carriers} />
                <CheckboxGroup label="Vehicles" options={lookups.data?.vehicles ?? []} value={values.vehicles} onChange={(v) => set("vehicles", v)} errors={decide.fields.vehicles} />
              </>
            )}
          </div>
        )}
        <Button type="submit" variant="primary" className="self-start" pending={decide.pending && !asking}>
          Save the decision
        </Button>
      </form>
      <ConfirmDialog
        open={asking}
        title={`Refuse the offer ${offer.reference}?`}
        confirmLabel="Refuse the offer"
        pending={decide.pending}
        error={decide.error}
        onConfirm={() => decide.submit(values)}
        onClose={() => setAsking(false)}
      >
        A refused offer cannot be accepted later.
      </ConfirmDialog>
    </Card>
  );
}
