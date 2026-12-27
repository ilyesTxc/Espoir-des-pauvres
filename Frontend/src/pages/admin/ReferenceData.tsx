import { useState, type FormEvent } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { FieldSpec, ReferenceElement, ReferenceList } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { DataTable } from "../../components/ui/DataTable";
import { FormError, QueryView } from "../../components/ui/feedback";
import { Select, TextArea, TextField } from "../../components/ui/fields";
import { Card, PageHeader } from "../../components/ui/layout";
import { Pagination } from "../../components/ui/Pagination";
import { AdminNav } from "./AdminNav";

interface Kind {
  key: string;
  title: string;
  singular: string;
}

/** The form of one list, drawn from the fields the server describes. */
function ElementForm({ path, method, fields, initial, submitLabel, onDone }: {
  path: string;
  method: "POST" | "PUT";
  fields: FieldSpec[];
  initial: Record<string, string>;
  submitLabel: string;
  onDone?: () => void;
}) {
  const [values, setValues] = useState(initial);
  const save = useSubmit<Record<string, string>>({
    path,
    method,
    onSuccess: () => {
      setValues(initial);
      onDone?.();
    },
  });
  const send = (event: FormEvent) => {
    event.preventDefault();
    save.submit(values);
  };
  return (
    <form onSubmit={send} className="flex flex-col gap-4" noValidate>
      <FormError error={save.error} />
      {fields.map((field) => {
        const props = {
          label: field.label,
          required: field.required,
          value: values[field.name] ?? "",
          errors: save.fields[field.name],
          onChange: (e: { target: { value: string } }) => setValues({ ...values, [field.name]: e.target.value }),
        };
        if (field.type === "select") return <Select key={field.name} {...props} options={field.choices} />;
        if (field.type === "textarea") return <TextArea key={field.name} {...props} />;
        return <TextField key={field.name} {...props} />;
      })}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="primary" pending={save.pending}>
          {submitLabel}
        </Button>
        {onDone && <Button onClick={onDone}>Cancel</Button>}
      </div>
    </form>
  );
}

function EditElement({ kind, id, onDone }: { kind: string; id: number; onDone: () => void }) {
  const element = useApi<ReferenceElement & { fields: FieldSpec[]; usage: string[] }>(`administration/reference/${kind}/${id}/`);
  return (
    <QueryView query={element}>
      {(data) =>
        data.id !== id ? null : (
          <Card title={`Edit ${data.label}`}>
            {data.usage.length > 0 && <p className="text-muted">Used by: {data.usage.join(", ")}.</p>}
            <ElementForm key={id} path={`administration/reference/${kind}/${id}/`} method="PUT" fields={data.fields} initial={data.values} submitLabel="Save" onDone={onDone} />
          </Card>
        )
      }
    </QueryView>
  );
}

function List({ kind }: { kind: string }) {
  const [params] = useSearchParams();
  const list = useApi<ReferenceList>(`administration/reference/${kind}/?${params}`);
  const [editing, setEditing] = useState<number | null>(null);
  const [removing, setRemoving] = useState<ReferenceElement | null>(null);
  const remove = useSubmit<ReferenceElement>({
    path: (element) => `administration/reference/${kind}/${element.id}/`,
    method: "DELETE",
    onSuccess: () => setRemoving(null),
  });
  return (
    <QueryView query={list}>
      {(data) => (
        <>
          <DataTable
            caption={data.title}
            rows={data.results}
            rowKey={(e) => e.id}
            empty="Nothing recorded yet."
            columns={[
              { header: "Name", cell: (e) => e.label },
              {
                header: "Actions",
                cell: (e) => (
                  <div className="flex flex-wrap gap-2">
                    <Button onClick={() => setEditing(e.id)} aria-label={`Edit ${e.label}`}>Edit</Button>
                    <Button variant="danger" onClick={() => setRemoving(e)} aria-label={`Delete ${e.label}`}>Delete</Button>
                  </div>
                ),
              },
            ]}
          />
          <Pagination page={data.page} pages={data.pages} count={data.count} />
          {editing !== null && <EditElement kind={kind} id={editing} onDone={() => setEditing(null)} />}
          <Card title={`New ${data.singular}`}>
            <ElementForm path={`administration/reference/${kind}/`} method="POST" fields={data.fields} initial={{}} submitLabel="Create" />
          </Card>
          <ConfirmDialog
            open={removing !== null}
            title={`Delete ${removing?.label}?`}
            confirmLabel="Delete"
            pending={remove.pending}
            error={remove.error}
            onConfirm={() => removing && remove.submit(removing)}
            onClose={() => {
              setRemoving(null);
              remove.reset();
            }}
          >
            A {data.singular} that is used cannot be deleted.
          </ConfirmDialog>
        </>
      )}
    </QueryView>
  );
}

export function ReferenceData() {
  const { kind } = useParams();
  const kinds = useApi<{ kinds: Kind[] }>("administration/reference/");
  const current = kinds.data?.kinds.find((k) => k.key === kind);
  return (
    <>
      <PageHeader title={current?.title ?? "Reference data"} />
      <AdminNav />
      <QueryView query={kinds}>
        {(data) => (
          <ul className="flex flex-wrap gap-3">
            {data.kinds.map((k) => (
              <li key={k.key}>
                <Link className="link" aria-current={k.key === kind ? "page" : undefined} to={`/app/administration/reference/${k.key}`}>
                  {k.title}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
      {kind && <List key={kind} kind={kind} />}
    </>
  );
}
