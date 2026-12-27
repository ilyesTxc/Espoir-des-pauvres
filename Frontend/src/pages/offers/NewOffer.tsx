import { Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { Lookups } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { FormError, QueryView } from "../../components/ui/feedback";
import { Checkbox } from "../../components/ui/fields";
import { Card, PageHeader } from "../../components/ui/layout";
import { DonorFields, type Donor } from "./DonorFields";
import { EMPTY_LINE, isFilled, LineFields, type LineValues } from "./LineFields";

interface NewOfferBody {
  donor: Donor;
  transport_needed: boolean;
  lines: LineValues[];
}

export function NewOffer() {
  const lookups = useApi<Lookups>("lookups/");
  const navigate = useNavigate();
  const [donor, setDonor] = useState<Donor>({ name: "", phone: "", address: "", email: "" });
  const [transport, setTransport] = useState(true);
  const [lines, setLines] = useState([{ key: 0, values: EMPTY_LINE }]);
  const create = useSubmit<NewOfferBody, { reference: string; message: string }>({
    path: "offers/",
    onSuccess: (result) => navigate(`/app/offers/${result.reference}`),
  });

  // Untouched lines are not sent; the server numbers the errors in the order sent.
  const sent = lines.filter((line) => isFilled(line.values));
  const lineError = (key: number) => (name: keyof LineValues) => {
    const index = sent.findIndex((line) => line.key === key);
    return create.fields[`lines.${index}.${name}`];
  };

  const send = (event: FormEvent) => {
    event.preventDefault();
    create.submit({ donor, transport_needed: transport, lines: sent.map((line) => line.values) });
  };

  // Errors that name the lines as a whole, not one field of one line.
  const general = Object.entries(create.fields).filter(([name]) => /^lines(\.[a-z]+)?$/.test(name));

  return (
    <>
      <PageHeader title="New offer" />
      <QueryView query={lookups}>
        {({ categories }) => (
          <form onSubmit={send} className="flex flex-col gap-6" noValidate>
            <FormError error={create.error} />
            <Card title="Donor">
              <DonorFields value={donor} onChange={setDonor} errors={(name) => create.fields[`donor.${name}`]} />
              <Checkbox label="Transport needed (otherwise the donor brings the items)" checked={transport} onChange={(e) => setTransport(e.target.checked)} />
            </Card>
            {lines.map((line, index) => (
              <Card key={line.key} title={`Line ${index + 1}`}>
                <LineFields
                  value={line.values}
                  categories={categories}
                  errors={lineError(line.key)}
                  onChange={(values) => setLines(lines.map((l) => (l.key === line.key ? { ...l, values } : l)))}
                />
                {lines.length > 1 && (
                  <Button variant="danger" className="self-start" onClick={() => setLines(lines.filter((l) => l.key !== line.key))}>
                    <Trash2 aria-hidden className="size-4" /> Remove line {index + 1}
                  </Button>
                )}
              </Card>
            ))}
            {general.map(([name, messages]) => (
              <p key={name} className="font-semibold text-danger">{messages.join(" ")}</p>
            ))}
            <div className="flex flex-wrap gap-3">
              <Button onClick={() => setLines([...lines, { key: Math.max(...lines.map((l) => l.key)) + 1, values: EMPTY_LINE }])}>
                <Plus aria-hidden className="size-4" /> Add a line
              </Button>
              <Button type="submit" variant="primary" pending={create.pending}>
                Save the offer
              </Button>
            </div>
          </form>
        )}
      </QueryView>
    </>
  );
}
