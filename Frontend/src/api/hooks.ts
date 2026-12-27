/** Reading (useApi) and writing (useSubmit) through the API, with TanStack Query. */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { useToast } from "../components/ui/toast";
import { api, ApiError, newSubmissionKey } from "./client";

const resource = (path: unknown) => String(path).split("?")[0];

export function useApi<T>(path: string, options: { enabled?: boolean } = {}) {
  return useQuery<T, ApiError>({
    queryKey: [path],
    queryFn: () => api<T>(path),
    // The previous page stays while the next page or filter of the same list loads; never the
    // data of another record.
    placeholderData: (previous, query) => (query && resource(query.queryKey[0]) === resource(path) ? previous : undefined),
    enabled: options.enabled,
  });
}

interface Submit<TBody, TResult> {
  path: string | ((body: TBody) => string);
  method?: "POST" | "PUT" | "DELETE";
  onSuccess?: (result: TResult, body: TBody) => void;
}

/**
 * A form or a button that changes data. `pending` disables the button, `error` carries the
 * message and the field errors of the server, and the server refuses a second send of the same
 * form (submission key, renewed after a success).
 */
export function useSubmit<TBody = void, TResult extends { message?: string } = { message?: string }>({
  path,
  method = "POST",
  onSuccess,
}: Submit<TBody, TResult>) {
  const client = useQueryClient();
  const toast = useToast();
  const key = useRef(newSubmissionKey());
  // A double click comes before the button is disabled, or after a fast server has answered:
  // the same data is not sent while sending, nor again right after its success.
  const sending = useRef(false);
  const done = useRef({ body: "", at: -Infinity });
  const mutation = useMutation<TResult, ApiError, TBody>({
    mutationFn: (body) =>
      api<TResult>(typeof path === "function" ? path(body) : path, {
        method,
        body: body ?? {},
        submissionKey: key.current,
      }),
    onSuccess: (result, body) => {
      key.current = newSubmissionKey();
      done.current = { body: JSON.stringify(body) ?? "", at: performance.now() };
      if (result.message) toast(result.message);
      void client.invalidateQueries();
      onSuccess?.(result, body);
    },
    onError: (error) => {
      // Someone else changed the data in the meantime: show the current state.
      if (error.status === 409) void client.invalidateQueries();
    },
    onSettled: () => {
      sending.current = false;
    },
  });
  return {
    submit: (body: TBody) => {
      const again = (JSON.stringify(body) ?? "") === done.current.body;
      if (sending.current || (again && performance.now() - done.current.at < 1000)) return;
      sending.current = true;
      mutation.mutate(body);
    },
    pending: mutation.isPending,
    error: mutation.error,
    fields: mutation.error?.fields ?? {},
    reset: mutation.reset,
  };
}
