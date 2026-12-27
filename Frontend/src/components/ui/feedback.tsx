import { AlertTriangle } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import type { ApiError } from "../../api/client";
import type { Status } from "../../api/types";
import { Forbidden, NotFound } from "../../pages/errors";
import { Button } from "./Button";
import { EmptyBox } from "./EmptyBox";

/** A status: its colour (tone) and always its text. It lights up when it changes on screen. */
export function Badge({ status }: { status: Status }) {
  const [first] = useState(status.value);
  return (
    <span key={status.value} className={`badge badge-${status.tone} ${status.value === first ? "" : "badge-flash"}`}>
      {status.label}
    </span>
  );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border-2 border-danger bg-surface p-4">
      <AlertTriangle aria-hidden className="size-5 shrink-0 text-danger" />
      <p className="flex-1 basis-60">{message}</p>
      {onRetry && <Button onClick={onRetry}>Try again</Button>}
    </div>
  );
}

/** The general message of a refused form (field errors are shown under their fields). */
export function FormError({ error }: { error: ApiError | null }) {
  if (!error) return null;
  // Errors of fields that have no control of their own are not lost.
  return <ErrorBanner message={error.message} />;
}

/** What to do next from an empty list. */
export interface Next {
  label: string;
  to: string;
}

export function EmptyState({ children, next }: { children: ReactNode; next: Next }) {
  return (
    <div className="expand flex flex-col items-center gap-3 rounded-lg border border-dashed border-control p-8 text-center text-muted">
      <EmptyBox />
      <p>{children}</p>
      <Link className="link min-h-11 content-center font-semibold" to={next.to}>
        {next.label}
      </Link>
    </div>
  );
}

export function Skeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div aria-busy="true" className="flex flex-col gap-3">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="h-8 animate-pulse rounded bg-surface-2" />
      ))}
    </div>
  );
}

interface Query<T> {
  data: T | undefined;
  error: ApiError | null;
  refetch: () => unknown;
}

/** The states of a page that reads data: loading, not found, forbidden, unreachable, data. */
export function QueryView<T>({ query, children }: { query: Query<T>; children: (data: T) => ReactNode }) {
  const { data, error } = query;
  if (error?.status === 404) return <NotFound />;
  if (error?.status === 403) return <Forbidden />;
  return (
    <>
      {error && <ErrorBanner message={error.message} onRetry={() => void query.refetch()} />}
      {data !== undefined ? children(data) : !error && <Skeleton />}
    </>
  );
}
