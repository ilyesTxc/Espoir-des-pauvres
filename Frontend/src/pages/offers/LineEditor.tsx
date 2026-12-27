import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useApi, useSubmit } from "../../api/hooks";
import type { Line, Lookups, OfferDetail } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Card } from "../../components/ui/layout";
import { SaveError } from "../../components/ui/SaveError";
import { UnsavedDialog } from "../../components/ui/UnsavedDialog";
import { useUnsavedWarning } from "../../lib/useUnsavedWarning";
import { EMPTY_LINE, LineFields, type LineValues } from "./LineFields";
import { useFields } from "../../lib/useFields";

/** The form of an added line (`line` null) or of a corrected one. */
function LineForm({ reference, line, onDone }: { reference: string; line: Line | null; onDone: () => void }) {
  const lookups = useApi<Lookups>("lookups/");
  const [initial] = useState<LineValues>(() =>
    line
      ? {
          category: line.category ? String(line.category.id) : "",
          nature: line.nature,
          quantity: String(line.quantity),
          description: line.description,
          properties: line.properties_text,
        }
      : EMPTY_LINE,
  );
  const form = useFields<LineValues>(initial);
  const unsaved = useUnsavedWarning(JSON.stringify(form.values) !== JSON.stringify(initial));
  // The version of the line as it was when the form opened, whatever is read afterwards.
  const [version] = useState(line?.version);
  const save = useSubmit<LineValues & { version?: number }>({
    path: line ? `offers/${reference}/lines/${line.id}/` : `offers/${reference}/lines/`,
    method: line ? "PUT" : "POST",
    onSuccess: () => {
      unsaved.release();
      onDone();
    },
  });
  return (
    <form onSubmit={form.onSubmit((values) => save.submit({ ...values, version }))} className="expand flex flex-col gap-4 rounded-lg border border-control p-4" noValidate>
      <SaveError error={save.error} />
      <UnsavedDialog blocker={unsaved.blocker} />
      <LineFields value={form.values} onChange={(line) => (Object.keys(line) as (keyof LineValues)[]).forEach((name) => form.set(name, line[name]))} categories={lookups.data?.categories ?? []} errors={(name) => save.fields[name]} />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="primary" pending={save.pending}>
          {line ? "Save the line" : "Add the line"}
        </Button>
        <Button onClick={onDone}>Cancel</Button>
      </div>
    </form>
  );
}

export function Lines({ offer }: { offer: OfferDetail }) {
  // "new", the id of the corrected line, or nothing.
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [removing, setRemoving] = useState<Line | null>(null);
  const remove = useSubmit<Line>({
    path: (line) => `offers/${offer.reference}/lines/${line.id}/`,
    method: "DELETE",
    onSuccess: () => setRemoving(null),
  });

  return (
    <Card title="Lines">
      <ul className="list-enter flex flex-col gap-3">
        {offer.lines.map((line) => (
          <li key={line.id} className="flex flex-col gap-2 rounded-lg border border-line p-3">
            <p className="font-semibold">
              {line.quantity} × {line.nature || "—"} <span className="text-muted">({line.category?.name ?? "no category"})</span>
            </p>
            {line.description && <p>{line.description}</p>}
            {line.properties_text && <p className="whitespace-pre-line text-muted">{line.properties_text}</p>}
            {offer.can_correct &&
              (editing === line.id ? (
                <LineForm reference={offer.reference} line={line} onDone={() => setEditing(null)} />
              ) : (
                <div className="flex flex-wrap gap-2">
                  <Button onClick={() => setEditing(line.id)} aria-label={`Edit the line ${line.nature}`}>
                    <Pencil aria-hidden className="size-4" /> Edit
                  </Button>
                  <Button variant="danger" onClick={() => setRemoving(line)} aria-label={`Delete the line ${line.nature}`}>
                    <Trash2 aria-hidden className="size-4" /> Delete
                  </Button>
                </div>
              ))}
          </li>
        ))}
      </ul>
      {offer.can_correct &&
        (editing === "new" ? (
          <LineForm reference={offer.reference} line={null} onDone={() => setEditing(null)} />
        ) : (
          <Button className="self-start" onClick={() => setEditing("new")}>
            <Plus aria-hidden className="size-4" /> Add a line
          </Button>
        ))}
      <ConfirmDialog
        open={removing !== null}
        title="Delete this line?"
        confirmLabel="Delete the line"
        pending={remove.pending}
        error={remove.error}
        onConfirm={() => removing && remove.submit(removing)}
        onClose={() => {
          setRemoving(null);
          remove.reset();
        }}
      >
        {removing?.quantity} × {removing?.nature}
      </ConfirmDialog>
    </Card>
  );
}
