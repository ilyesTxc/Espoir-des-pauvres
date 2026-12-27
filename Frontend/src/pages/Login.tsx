import { useQueryClient } from "@tanstack/react-query";
import { Navigate, useLocation, useNavigate } from "react-router";
import { useApi, useSubmit } from "../api/hooks";
import type { Me } from "../api/types";
import { Button } from "../components/ui/Button";
import { ErrorBanner, FormError } from "../components/ui/feedback";
import { TextField } from "../components/ui/fields";
import { Card, PageHeader } from "../components/ui/layout";
import { useFields } from "../lib/useFields";

export interface LoginState {
  from?: string;
  expired?: boolean;
}

export function Login() {
  const state = (useLocation().state ?? {}) as LoginState;
  const navigate = useNavigate();
  const client = useQueryClient();
  const me = useApi<Me>("me/");
  const form = useFields({ username: "", password: "" });
  // Only a page of the application: never an address given from outside.
  const target = state.from?.startsWith("/app/") ? state.from : "/app/dashboard";
  const login = useSubmit<{ username: string; password: string }, Me & { message?: string }>({
    path: "login/",
    onSuccess: (member) => {
      client.clear();
      client.setQueryData(["me/"], member);
      navigate(target, { replace: true });
    },
  });

  if (me.data) return <Navigate to={target} replace />;

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-6 p-4">
      <p className="text-center font-bold text-primary">L'espoir des Pauvres</p>
      <Card>
        <PageHeader title="Log in" />
        {state.expired && !login.error && <ErrorBanner message="Your session has ended. Please log in again." />}
        <FormError error={login.error} />
        <form onSubmit={form.onSubmit(login.submit)} className="flex flex-col gap-4" noValidate>
          <TextField label="Username" autoComplete="username" {...form.bind("username")} errors={login.fields.username} />
          <TextField label="Password" type="password" autoComplete="current-password" {...form.bind("password")} errors={login.fields.password} />
          <Button type="submit" variant="primary" pending={login.pending}>
            Log in
          </Button>
        </form>
      </Card>
    </main>
  );
}
