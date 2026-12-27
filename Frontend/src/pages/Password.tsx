import { useState, type FormEvent } from "react";
import { useSubmit } from "../api/hooks";
import { Button } from "../components/ui/Button";
import { FormError } from "../components/ui/feedback";
import { TextField } from "../components/ui/fields";
import { Card, PageHeader } from "../components/ui/layout";

const EMPTY = { old_password: "", new_password: "", new_password_again: "" };

export function Password() {
  const [values, setValues] = useState(EMPTY);
  const change = useSubmit<typeof EMPTY>({ path: "password/", onSuccess: () => setValues(EMPTY) });
  const field = (name: keyof typeof EMPTY, label: string, autoComplete: string) => (
    <TextField
      label={label}
      type="password"
      autoComplete={autoComplete}
      value={values[name]}
      onChange={(e) => setValues({ ...values, [name]: e.target.value })}
      errors={change.fields[name]}
    />
  );
  const send = (event: FormEvent) => {
    event.preventDefault();
    change.submit(values);
  };
  return (
    <>
      <PageHeader title="Change my password" />
      <div className="max-w-md">
        <Card>
          <FormError error={change.error} />
          <form onSubmit={send} className="flex flex-col gap-4" noValidate>
            {field("old_password", "Current password", "current-password")}
            {field("new_password", "New password", "new-password")}
            {field("new_password_again", "New password again", "new-password")}
            <Button type="submit" variant="primary" pending={change.pending}>
              Change my password
            </Button>
          </form>
        </Card>
      </div>
    </>
  );
}
