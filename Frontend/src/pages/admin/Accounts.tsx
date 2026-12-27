import { useState } from "react";
import { useSearchParams } from "react-router";
import { useApi, useSubmit } from "../../api/hooks";
import type { Account, Page, Status } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { DataTable } from "../../components/ui/DataTable";
import { Badge, FormError, QueryView } from "../../components/ui/feedback";
import { Checkbox, TextField } from "../../components/ui/fields";
import { Card, PageHeader } from "../../components/ui/layout";
import { Pagination } from "../../components/ui/Pagination";
import { formatDateTime } from "../../lib/format";
import { AdminNav } from "./AdminNav";
import { useFields } from "../../lib/useFields";

type Values = Record<string, string | boolean>;

/** A form of text fields (and the administrator box) sent as it is. */
function AccountForm({ path, method, fields, initial, submitLabel, onDone, admin }: {
  path: string;
  method: "POST" | "PUT";
  fields: { name: string; label: string; type?: string }[];
  initial: Values;
  submitLabel: string;
  onDone?: () => void;
  admin?: boolean;
}) {
  const form = useFields(initial);
  const save = useSubmit<Values>({
    path,
    method,
    onSuccess: () => {
      form.reset();
      onDone?.();
    },
  });
  return (
    <form onSubmit={form.onSubmit(save.submit)} className="flex flex-col gap-4" noValidate>
      <FormError error={save.error} />
      <div className="grid gap-4 sm:grid-cols-2">
        {fields.map(({ name, label, type = "text" }) => (
          <TextField
            key={name}
            label={label}
            type={type}
            autoComplete={type === "password" ? "new-password" : "off"}
            {...form.bind(name)}
            errors={save.fields[name]}
          />
        ))}
      </div>
      {admin && <Checkbox label="Administrator" checked={Boolean(form.values.is_admin)} onChange={(e) => form.set("is_admin", e.target.checked)} errors={save.fields.is_admin} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="primary" pending={save.pending}>
          {submitLabel}
        </Button>
        {onDone && <Button onClick={onDone}>Cancel</Button>}
      </div>
    </form>
  );
}

// Accounts have no status in the API: a flag, shown as the other states are.
const ACTIVE: Status = { value: "active", label: "Active", tone: "success" };
const DEACTIVATED: Status = { value: "deactivated", label: "Deactivated", tone: "neutral" };

const DETAILS = [
  { name: "full_name", label: "Full name" },
  { name: "phone", label: "Phone", type: "tel" },
  { name: "email", label: "Email", type: "email" },
];

export function Accounts() {
  const [params] = useSearchParams();
  const accounts = useApi<Page<Account>>(`administration/accounts/?${params}`);
  const [open, setOpen] = useState<{ account: Account; form: "edit" | "password" } | null>(null);
  const [leaving, setLeaving] = useState<Account | null>(null);
  const deactivate = useSubmit<Account>({ path: (a) => `administration/accounts/${a.id}/deactivate/`, onSuccess: () => setLeaving(null) });
  const reactivate = useSubmit<Account>({ path: (a) => `administration/accounts/${a.id}/reactivate/` });

  return (
    <>
      <PageHeader title="Accounts" />
      <AdminNav />
      <QueryView query={accounts}>
        {(data) => (
          <>
            <FormError error={reactivate.error} />
            <DataTable
              caption="Accounts"
              rows={data.results}
              rowKey={(a) => a.id}
              empty="No account."
              next={{ label: "Back to the dashboard", to: "/app/dashboard" }}
              columns={[
                { header: "Username", cell: (a) => a.username },
                { header: "Full name", cell: (a) => a.full_name },
                { header: "Role", cell: (a) => (a.is_admin ? "Administrator" : "Member") },
                { header: "State", cell: (a) => <Badge status={a.is_active ? ACTIVE : DEACTIVATED} /> },
                { header: "Last login", cell: (a) => formatDateTime(a.last_login) },
                {
                  header: "Actions",
                  cell: (a) => (
                    <div className="flex flex-wrap gap-2">
                      <Button onClick={() => setOpen({ account: a, form: "edit" })} aria-label={`Edit ${a.username}`}>Edit</Button>
                      <Button onClick={() => setOpen({ account: a, form: "password" })} aria-label={`Set the password of ${a.username}`}>Password</Button>
                      {a.is_active ? (
                        <Button variant="danger" onClick={() => setLeaving(a)} aria-label={`Deactivate ${a.username}`}>Deactivate</Button>
                      ) : (
                        <Button onClick={() => reactivate.submit(a)} aria-label={`Reactivate ${a.username}`}>Reactivate</Button>
                      )}
                    </div>
                  ),
                },
              ]}
            />
            <Pagination page={data.page} pages={data.pages} count={data.count} />
          </>
        )}
      </QueryView>
      {open?.form === "edit" && (
        <Card title={`Edit ${open.account.username}`}>
          <AccountForm
            key={`edit-${open.account.id}`}
            path={`administration/accounts/${open.account.id}/`}
            method="PUT"
            fields={DETAILS}
            initial={{ full_name: open.account.full_name, phone: open.account.phone, email: open.account.email, is_admin: open.account.is_admin }}
            submitLabel="Save the account"
            onDone={() => setOpen(null)}
            admin
          />
        </Card>
      )}
      {open?.form === "password" && (
        <Card title={`New password of ${open.account.username}`}>
          <p>Their sessions will be closed.</p>
          <AccountForm
            key={`password-${open.account.id}`}
            path={`administration/accounts/${open.account.id}/password/`}
            method="POST"
            fields={[
              { name: "password", label: "New password", type: "password" },
              { name: "password_again", label: "New password again", type: "password" },
            ]}
            initial={{ password: "", password_again: "" }}
            submitLabel="Save the new password"
            onDone={() => setOpen(null)}
          />
        </Card>
      )}
      <Card title="New account">
        <AccountForm
          path="administration/accounts/"
          method="POST"
          fields={[{ name: "username", label: "Username" }, ...DETAILS, { name: "password", label: "Password", type: "password" }]}
          initial={{ username: "", full_name: "", phone: "", email: "", password: "" }}
          submitLabel="Create the account"
        />
      </Card>
      <ConfirmDialog
        open={leaving !== null}
        title={`Deactivate ${leaving?.username}?`}
        confirmLabel="Deactivate the account"
        pending={deactivate.pending}
        error={deactivate.error}
        onConfirm={() => leaving && deactivate.submit(leaving)}
        onClose={() => {
          setLeaving(null);
          deactivate.reset();
        }}
      >
        This person will no longer be able to log in, and their sessions are closed.
      </ConfirmDialog>
    </>
  );
}
