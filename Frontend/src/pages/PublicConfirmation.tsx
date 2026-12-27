/** The page of a personal link, without login: for the people who receive it, often on a phone. */

import { Check, X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useParams } from "react-router";
import { useApi, useSubmit } from "../api/hooks";
import type { PublicConfirmation as Summary } from "../api/types";
import { Button } from "../components/ui/Button";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { ErrorBanner, FormError, Skeleton } from "../components/ui/feedback";
import { TextArea, TextField } from "../components/ui/fields";
import { Card, Facts, PageHeader } from "../components/ui/layout";
import { formatDate, formatDateTime } from "../lib/format";

type Result = { outcome: string; message: string };

const TITLES = { answer: "Please confirm", delivery: "Confirm the delivery", sale: "Confirm the sale" };

function Answer({ base, onDone }: { base: string; onDone: (message: string) => void }) {
  const [refusing, setRefusing] = useState(false);
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  const done = (result: Result) => onDone(result.message);
  const confirm = useSubmit<void, Result>({ path: `${base}confirm/`, onSuccess: done });
  const refuse = useSubmit<{ reason: string }, Result>({ path: `${base}refuse/`, onSuccess: done });

  const send = (event: FormEvent) => {
    event.preventDefault();
    setAsking(true);
  };

  return (
    <Card title="Your answer">
      <FormError error={confirm.error} />
      {!refusing ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <Button variant="primary" className="min-h-16 text-xl" pending={confirm.pending} onClick={() => confirm.submit()}>
            <Check aria-hidden className="size-6" /> Confirm
          </Button>
          <Button variant="danger" className="min-h-16 text-xl" onClick={() => setRefusing(true)}>
            <X aria-hidden className="size-6" /> Refuse
          </Button>
        </div>
      ) : (
        <form onSubmit={send} className="flex flex-col gap-4" noValidate>
          {!asking && <FormError error={refuse.error} />}
          <TextArea label="Reason for refusal" rows={4} maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} errors={refuse.fields.reason} />
          <div className="grid gap-3 sm:grid-cols-2">
            <Button type="submit" variant="danger" className="min-h-16 text-xl">
              Send my refusal
            </Button>
            <Button className="min-h-16" onClick={() => setRefusing(false)}>
              Back
            </Button>
          </div>
        </form>
      )}
      <ConfirmDialog
        open={asking}
        title="Refuse this order?"
        confirmLabel="Yes, refuse"
        pending={refuse.pending}
        error={refuse.error}
        onConfirm={() => refuse.submit({ reason })}
        onClose={() => setAsking(false)}
      >
        Your answer cannot be changed afterwards.
      </ConfirmDialog>
    </Card>
  );
}

function Delivery({ base, onDone }: { base: string; onDone: (message: string) => void }) {
  const deliver = useSubmit<void, Result>({ path: `${base}delivery/`, onSuccess: (r) => onDone(r.message) });
  return (
    <Card title="Delivery">
      <p>Confirm once the items have been delivered.</p>
      <FormError error={deliver.error} />
      <Button variant="primary" className="min-h-16 text-xl" pending={deliver.pending} onClick={() => deliver.submit()}>
        <Check aria-hidden className="size-6" /> Confirm the delivery
      </Button>
    </Card>
  );
}

function Sale({ base, onDone }: { base: string; onDone: (message: string) => void }) {
  const [values, setValues] = useState({ sale_date: "", paid_amount: "" });
  const sell = useSubmit<typeof values, Result>({ path: `${base}sale/`, onSuccess: (r) => onDone(r.message) });
  const send = (event: FormEvent) => {
    event.preventDefault();
    sell.submit(values);
  };
  return (
    <Card title="Sale">
      <FormError error={sell.error} />
      <form onSubmit={send} className="flex flex-col gap-4" noValidate>
        <TextField label="Sale date" type="date" value={values.sale_date} onChange={(e) => setValues({ ...values, sale_date: e.target.value })} errors={sell.fields.sale_date} />
        <TextField label="Amount paid back (DT)" type="number" step="0.001" inputMode="decimal" value={values.paid_amount} onChange={(e) => setValues({ ...values, paid_amount: e.target.value })} errors={sell.fields.paid_amount} />
        <Button type="submit" variant="primary" className="min-h-16 text-xl" pending={sell.pending}>
          Confirm the sale
        </Button>
      </form>
    </Card>
  );
}

export function PublicConfirmation() {
  const { token = "" } = useParams();
  const base = `confirmations/${encodeURIComponent(token)}/`;
  const [recorded, setRecorded] = useState("");
  // Not read again after the answer: the link would then say "already answered".
  const summary = useApi<Summary>(base, { enabled: !recorded });
  const data = summary.data;

  let content;
  if (recorded) {
    content = (
      <>
        <PageHeader title="Thank you" />
        <p className="text-xl">{recorded}</p>
      </>
    );
  } else if (summary.error && !data) {
    content = (
      <>
        <PageHeader title={summary.error.status === 404 ? "Link not found" : "This link cannot be used"} />
        <ErrorBanner message={summary.error.message} onRetry={summary.error.status === 0 ? () => void summary.refetch() : undefined} />
      </>
    );
  } else if (!data) {
    content = <Skeleton />;
  } else {
    const Action = { answer: Answer, delivery: Delivery, sale: Sale }[data.step];
    content = (
      <>
        <PageHeader title={TITLES[data.step]} />
        <p>
          {data.party_name}, you are asked as the {data.party.toLowerCase()} of order {data.order}.
          {data.expires_at && ` This link expires on ${formatDateTime(data.expires_at)}.`}
        </p>
        <Card title={`Order ${data.order}`}>
          <Facts items={data.rows.map((row): [string, string | null] => [row.label, row.type === "date" ? formatDate(row.value) : row.value])} />
          {data.lines.length > 0 && (
            <ul className="list-disc pl-5">
              {data.lines.map((line, index) => (
                <li key={index}>
                  {line.quantity} × {line.nature}
                  {line.description && ` (${line.description})`}
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Action base={base} onDone={setRecorded} />
      </>
    );
  }
  return (
    <main className="mx-auto flex max-w-xl flex-col gap-5 p-4">
      <p className="font-bold text-primary">L'espoir des Pauvres</p>
      {content}
    </main>
  );
}
