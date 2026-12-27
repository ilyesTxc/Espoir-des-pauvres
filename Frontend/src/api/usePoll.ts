import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { api } from "./client";

export const POLL_MS = 30_000;

/**
 * Reads `path` again every 30 s and gives the answer to whoever shows it (useApi on the same
 * path). Nothing is asked while the tab is hidden. The reads are marked as background ones, so
 * the session still ends after an hour without the member doing anything.
 */
export function usePoll(path: string) {
  const client = useQueryClient();
  useEffect(() => {
    const timer = window.setInterval(async () => {
      if (document.visibilityState === "hidden") return;
      const asked = Date.now();
      try {
        const data = await api(path, { background: true });
        // What was read after a change made meanwhile is newer: it stays.
        if ((client.getQueryState([path])?.dataUpdatedAt ?? 0) <= asked) client.setQueryData([path], data);
      } catch {
        // An ended session and an unreachable server are announced by api() itself.
      }
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [client, path]);
}
