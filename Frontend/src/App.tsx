import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router";
import { api, SESSION_ENDED } from "./api/client";
import { useApi } from "./api/hooks";
import type { Me } from "./api/types";
import { AppLayout } from "./components/layout/AppLayout";
import { ErrorBanner, Skeleton } from "./components/ui/feedback";
import { Accounts } from "./pages/admin/Accounts";
import { AnnualReport } from "./pages/admin/AnnualReport";
import { Backups } from "./pages/admin/Backups";
import { ReferenceData } from "./pages/admin/ReferenceData";
import { Dashboard } from "./pages/Dashboard";
import { Forbidden, NotFound } from "./pages/errors";
import { Help } from "./pages/Help";
import { Home } from "./pages/home/Home";
import { Login } from "./pages/Login";
import { EditOffer } from "./pages/offers/EditOffer";
import { Notifications } from "./pages/Notifications";
import { NewOffer } from "./pages/offers/NewOffer";
import { OfferDetail } from "./pages/offers/OfferDetail";
import { OfferList } from "./pages/offers/OfferList";
import { Password } from "./pages/Password";
import { NewRedistribution } from "./pages/redistributions/NewRedistribution";
import { RedistributionDetail } from "./pages/redistributions/RedistributionDetail";
import { RedistributionList } from "./pages/redistributions/RedistributionList";
import { PublicConfirmation } from "./pages/PublicConfirmation";
import { Statistics } from "./pages/Statistics";
import { Item } from "./pages/stock/Item";
import { SearchPage } from "./pages/stock/SearchPage";
import { Stock } from "./pages/stock/Stock";

/** The pages of a logged-in member; anyone else is sent to the login page. */
function Protected() {
  const me = useApi<Me>("me/");
  const location = useLocation();
  const client = useQueryClient();
  const [ending, setEnding] = useState<"expired" | "logout" | null>(null);

  // Forget everything read for this member; the redirection below then applies.
  const end = useCallback(
    (reason: "expired" | "logout") => {
      setEnding(reason);
      client.removeQueries({ predicate: (query) => query.queryKey[0] !== "me/" });
      client.setQueryData(["me/"], null);
    },
    [client],
  );

  useEffect(() => {
    // Only when someone was logged in: a first visit is not an ended session.
    if (!me.data) return;
    const expired = () => end("expired");
    window.addEventListener(SESSION_ENDED, expired);
    return () => window.removeEventListener(SESSION_ENDED, expired);
  }, [me.data, end]);

  const logout = async () => {
    await api("logout/", { method: "POST" }).catch(() => null);
    end("logout");
  };

  if (me.data) return <AppLayout me={me.data} onLogout={() => void logout()} />;
  if (me.data === null || me.error?.status === 401) {
    const state = ending === "logout" ? {} : { from: location.pathname, expired: ending === "expired" };
    return <Navigate to="/app/login" replace state={state} />;
  }
  return (
    <main className="mx-auto max-w-md p-6">
      {me.error ? <ErrorBanner message={me.error.message} onRetry={() => void me.refetch()} /> : <Skeleton />}
    </main>
  );
}

/** Administration pages: the server refuses anyway; this only shows the right page. */
function AdminOnly({ children }: { children: React.ReactNode }) {
  const me = useApi<Me>("me/");
  return me.data?.is_admin ? children : <Forbidden />;
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/app" replace />} />
      <Route path="/confirm/:token" element={<PublicConfirmation />} />
      <Route path="/app" element={<Home />} />
      <Route path="/app/login" element={<Login />} />
      <Route path="/app" element={<Protected />}>
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="offers" element={<OfferList />} />
        <Route path="offers/new" element={<NewOffer />} />
        <Route path="offers/:reference" element={<OfferDetail />} />
        <Route path="offers/:reference/edit" element={<EditOffer />} />
        <Route path="stock" element={<Stock />} />
        <Route path="stock/items/:reference" element={<Item />} />
        <Route path="search" element={<SearchPage />} />
        <Route path="redistributions" element={<RedistributionList />} />
        <Route path="redistributions/new/:reference" element={<NewRedistribution />} />
        <Route path="redistributions/:id" element={<RedistributionDetail />} />
        <Route path="statistics" element={<Statistics />} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="administration" element={<AdminOnly><Accounts /></AdminOnly>} />
        <Route path="administration/reference/:kind?" element={<AdminOnly><ReferenceData /></AdminOnly>} />
        <Route path="administration/annual-report" element={<AdminOnly><AnnualReport /></AdminOnly>} />
        <Route path="administration/backups" element={<AdminOnly><Backups /></AdminOnly>} />
        <Route path="help" element={<Help />} />
        <Route path="password" element={<Password />} />
        <Route path="*" element={<NotFound />} />
      </Route>
      <Route path="*" element={<main className="p-6"><NotFound /></main>} />
    </Routes>
  );
}
