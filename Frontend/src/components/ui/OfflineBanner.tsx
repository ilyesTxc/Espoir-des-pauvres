import { useQueryClient } from "@tanstack/react-query";
import { WifiOff } from "lucide-react";
import { useEffect, useState } from "react";
import { api, SERVER_REACHABLE } from "../../api/client";

export const RETRY_MS = 5_000;

/** Shown while the API cannot be reached; it asks again by itself and goes when it answers. */
export function OfflineBanner() {
  const [offline, setOffline] = useState(false);
  const client = useQueryClient();

  useEffect(() => {
    const told = (event: Event) => setOffline(!(event as CustomEvent<boolean>).detail);
    const cut = () => setOffline(true);
    window.addEventListener(SERVER_REACHABLE, told);
    window.addEventListener("offline", cut);
    return () => {
      window.removeEventListener(SERVER_REACHABLE, told);
      window.removeEventListener("offline", cut);
    };
  }, []);

  useEffect(() => {
    if (!offline) return;
    // A public address, read without renewing the session.
    const timer = window.setInterval(() => void api("csrf/", { background: true }).catch(() => {}), RETRY_MS);
    return () => {
      window.clearInterval(timer);
      // What could not be read meanwhile is read now.
      void client.refetchQueries({ predicate: (query) => query.state.status === "error" });
    };
  }, [offline, client]);

  return (
    <div role="status">
      {offline && (
        <p className="expand sticky top-0 z-40 flex items-center justify-center gap-2 border-b-2 border-warning bg-surface px-4 py-2 font-semibold">
          <WifiOff aria-hidden className="size-5 shrink-0 text-warning" />
          You are offline: the server cannot be reached. Trying again…
        </p>
      )}
    </div>
  );
}
