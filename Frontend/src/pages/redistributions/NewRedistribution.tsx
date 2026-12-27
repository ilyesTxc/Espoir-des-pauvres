import { CalendarDays, Gift, Store, Warehouse } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { ItemDetail, Lookups, Named } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ErrorBanner, FormError, QueryView } from "../../components/ui/feedback";
import { CheckboxGroup, Select, TextField } from "../../components/ui/fields";
import { Card, PageHeader } from "../../components/ui/layout";
import { UnsavedDialog } from "../../components/ui/UnsavedDialog";
import { useUnsavedWarning } from "../../lib/useUnsavedWarning";

interface FieldSpec {
  name: string;
  label: string;
  type?: "date" | "text" | "number" | "email" | "tel";
  choices?: keyof Lookups;
}

/** The four destinations and the fields of each one; the server checks what is required. */
const DESTINATIONS: { value: string; label: string; text: string; icon: typeof Gift; fields: FieldSpec[] }[] = [
  {
    value: "GARDE_MEUBLE",
    label: "Garde-meuble",
    text: "Handed over to a collector",
    icon: Warehouse,
    fields: [
      { name: "deposit_date", label: "Hand-over date", type: "date" },
      { name: "collector", label: "Collector", choices: "beneficiaries" },
    ],
  },
  {
    value: "BIANNUAL_SALE",
    label: "Bi-annual sale",
    text: "Sold to a buyer",
    icon: CalendarDays,
    fields: [
      { name: "estimated_amount", label: "Estimated amount (DT)", type: "number" },
      { name: "obtained_amount", label: "Obtained amount (DT)", type: "number" },
      { name: "buyer_name", label: "Buyer" },
      { name: "buyer_phone", label: "Buyer's phone", type: "tel" },
      { name: "buyer_email", label: "Buyer's email", type: "email" },
    ],
  },
  {
    value: "DEPOT_VENTE",
    label: "Dépôt-vente",
    text: "Left at a shop, can be taken back",
    icon: Store,
    fields: [
      { name: "shop", label: "Dépôt-vente", choices: "shops" },
      { name: "deposit_date", label: "Deposit date", type: "date" },
      { name: "estimated_amount", label: "Estimated amount (DT)", type: "number" },
    ],
  },
  {
    value: "DIRECT_GIFT",
    label: "Direct gift",
    text: "Given to a beneficiary",
    icon: Gift,
    fields: [
      { name: "requester", label: "Requester", choices: "requesters" },
      { name: "beneficiary", label: "Beneficiary", choices: "beneficiaries" },
      { name: "request_date", label: "Request date", type: "date" },
      { name: "transport_date", label: "Transport date (if any)", type: "date" },
    ],
  },
];

type Body = Record<string, string | number[]>;

function RedistributionForm({ reference, lookups }: { reference: string; lookups: Lookups }) {
  const navigate = useNavigate();
  const [chosen, setChosen] = useState<string>("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [carriers, setCarriers] = useState<number[]>([]);
  const unsaved = useUnsavedWarning(Object.values(values).some(Boolean) || carriers.length > 0);
  const record = useSubmit<Body, { id: number; message: string }>({
    path: `items/${reference}/redistributions/`,
    onSuccess: (result) => {
      unsaved.release();
      navigate(`/app/redistributions/${result.id}`);
    },
  });
  const destination = DESTINATIONS.find((d) => d.value === chosen);
  const set = (name: string, value: string) => setValues({ ...values, [name]: value });

  const send = (event: FormEvent) => {
    event.preventDefault();
    if (!destination) return;
    const names = ["date", ...destination.fields.map((field) => field.name)];
    const body: Body = Object.fromEntries(names.map((name) => [name, values[name] ?? ""]));
    record.submit({ ...body, destination: chosen, ...(chosen === "DIRECT_GIFT" ? { carriers } : {}) });
  };

  return (
    <form onSubmit={send} className="flex flex-col gap-6" noValidate>
      <UnsavedDialog blocker={unsaved.blocker} />
      <fieldset>
        <legend className="mb-2 font-semibold">Destination</legend>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {DESTINATIONS.map(({ value, label, text, icon: Icon }) => (
            <label key={value} className="flex cursor-pointer flex-col gap-2 rounded-xl border-2 border-line bg-surface p-4 has-checked:border-primary has-focus-visible:outline-3 has-focus-visible:outline-primary">
              <span className="flex items-center justify-between">
                <Icon aria-hidden className="size-7 text-primary" />
                <input
                  type="radio"
                  name="destination"
                  className="size-5 accent-primary"
                  aria-labelledby={`${value}-name`}
                  aria-describedby={`${value}-text`}
                  checked={chosen === value}
                  onChange={() => {
                    setChosen(value);
                    setValues({});
                    record.reset();
                  }}
                />
              </span>
              <span id={`${value}-name`} className="font-semibold">{label}</span>
              <span id={`${value}-text`} className="text-muted">{text}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <FormError error={record.error} />
      {destination && (
        <Card title={destination.label}>
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField label="Date" type="date" hint="Today if empty." value={values.date ?? ""} onChange={(e) => set("date", e.target.value)} errors={record.fields.date} />
            {destination.fields.map(({ name, label, type = "text", choices }) =>
              choices ? (
                <Select
                  key={name}
                  label={label}
                  empty="Choose…"
                  options={(lookups[choices] as Named[]).map((c) => ({ value: c.id, label: c.name }))}
                  value={values[name] ?? ""}
                  onChange={(e) => set(name, e.target.value)}
                  errors={record.fields[name]}
                />
              ) : (
                <TextField key={name} label={label} type={type} step={type === "number" ? "0.001" : undefined} value={values[name] ?? ""} onChange={(e) => set(name, e.target.value)} errors={record.fields[name]} />
              ),
            )}
          </div>
          {chosen === "DIRECT_GIFT" && <CheckboxGroup label="Carriers" options={lookups.carriers} value={carriers} onChange={setCarriers} errors={record.fields.carriers} />}
          <Button type="submit" variant="primary" className="self-start" pending={record.pending}>
            Save the redistribution
          </Button>
        </Card>
      )}
    </form>
  );
}

export function NewRedistribution() {
  const { reference = "" } = useParams();
  const item = useApi<ItemDetail>(`items/${encodeURIComponent(reference)}/`);
  const lookups = useApi<Lookups>("lookups/");
  return (
    <>
      <PageHeader title={`Redistribute ${reference}`} />
      <QueryView query={item}>
        {(found) =>
          found.can_redistribute ? (
            <>
              <p>
                {found.category} · {found.description} · {found.place}
              </p>
              <QueryView query={lookups}>{(data) => <RedistributionForm reference={found.reference} lookups={data} />}</QueryView>
            </>
          ) : (
            <ErrorBanner message="This item is no longer in stock" />
          )
        }
      </QueryView>
    </>
  );
}
