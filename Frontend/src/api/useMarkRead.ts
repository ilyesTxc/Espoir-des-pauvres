import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "../components/ui/toast";
import { api } from "./client";
import type { Me, Notifications } from "./types";

const isPanel = (query: { queryKey: readonly unknown[] }) => String(query.queryKey[0]).startsWith("notifications/?");

/**
 * Marks one notification (its id) or all of them (null) as read. Shown at once, then checked with
 * the server: if it refuses, what was there comes back with a message. Only for this: decisions,
 * confirmations and redistributions wait for the server.
 */
export function useMarkRead() {
  const client = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: (id: number | null) => api(id === null ? "notifications/read/" : `notifications/${id}/read/`, { method: "POST", body: {} }),
    onMutate: async (id) => {
      await client.cancelQueries({ predicate: isPanel });
      const panels = client.getQueriesData<Notifications>({ predicate: isPanel });
      const me = client.getQueryData<Me>(["me/"]);
      let marked = 0;
      client.setQueriesData<Notifications>({ predicate: isPanel }, (panel) => {
        if (!panel) return panel;
        const results = panel.results.map((notice) => (id === null || notice.id === id ? { ...notice, read: true } : notice));
        marked = id === null ? panel.unread : results.filter((n, i) => n.read && !panel.results[i].read).length;
        return { ...panel, results, unread: Math.max(0, panel.unread - marked) };
      });
      if (me) client.setQueryData<Me>(["me/"], { ...me, unread: id === null ? 0 : Math.max(0, me.unread - marked) });
      return { panels, me };
    },
    onError: (error, _id, before) => {
      before?.panels.forEach(([key, panel]) => client.setQueryData(key, panel));
      if (before?.me) client.setQueryData(["me/"], before.me);
      toast(`Not marked as read: ${error.message}`, "error");
    },
    onSettled: () => client.invalidateQueries(),
  });
}
