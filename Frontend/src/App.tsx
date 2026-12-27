import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router";
import { SESSION_ENDED } from "./api/client";
import { useApi } from "./api/hooks";
import type { Me } from "./api/types";
import { AppLayout } from "./components/layout/AppLayout";
import { ErrorBanner, Skeleton } from "./components/ui/feedback";
import { Dashboard } from "./pages/Dashboard";
import { Forbidden, NotFound } from "./pages/errors";
import { Login } from "./pages/Login";
import { Password } from "./pages/Password";

/** The pages of a logged-in member; anyone else is sent to the login page. */
function Protected() {
  const me = useApi<Me>("me/");
  const location = useLocation();
  const navigate = useNavigate();
  const client = useQueryClient();

  useEffect(() => {
    const ended = () => {
      client.clear();
      client.setQueryData(["me/"], null);
      navigate("/app/login", { replace: true, state: { from: location.pathname, expired: true } });
    };
    // Only when someone was logged in: a first visit is not an ended session.
    if (!me.data) return;
    window.addEventListener(SESSION_ENDED, ended);
    return () => window.removeEventListener(SESSION_ENDED, ended);
  }, [me.data, client, navigate, location.pathname]);

  if (me.data) return <AppLayout me={me.data} />;
  if (me.data === null || me.error?.status === 401) {
    return <Navigate to="/app/login" replace state={{ from: location.pathname }} />;
  }
  return (
    <main className="mx-auto max-w-md p-6">
      {me.error ? <ErrorBanner message={me.error.message} onRetry={() => void me.refetch()} /> : <Skeleton />}
    </main>
  );
}

/** Administration pages: the server refuses anyway; this only shows the right page. */
export function AdminOnly({ children }: { children: React.ReactNode }) {
  const me = useApi<Me>("me/");
  return me.data?.is_admin ? children : <Forbidden />;
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/app" replace />} />
      <Route path="/app/login" element={<Login />} />
      <Route path="/app" element={<Protected />}>
        <Route index element={<Dashboard />} />
        <Route path="password" element={<Password />} />
        <Route path="*" element={<NotFound />} />
      </Route>
      <Route path="*" element={<main className="p-6"><NotFound /></main>} />
    </Routes>
  );
}
