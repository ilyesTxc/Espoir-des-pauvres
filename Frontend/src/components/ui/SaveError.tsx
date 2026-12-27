import { RefreshCw } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { ApiError } from "../../api/client";
import { reloadPage } from "../../lib/useUnsavedWarning";
import { Button } from "./Button";
import { ErrorBanner, FormError } from "./feedback";

const reloadButton = (
  <Button className="self-start" variant="primary" onClick={reloadPage}>
    <RefreshCw aria-hidden className="size-4" /> Reload
  </Button>
);

function Conflict({ message }: { message: string }) {
  const [closed, setClosed] = useState(false);
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    if (!closed && !ref.current?.open) ref.current?.showModal();
  }, [closed]);
  if (closed) {
    return (
      <>
        <ErrorBanner message={message} />
        {reloadButton}
      </>
    );
  }
  return (
    <dialog ref={ref} onClose={() => setClosed(true)} aria-labelledby={id} className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-xl border border-line bg-surface p-0 text-text backdrop:bg-black/60">
      <div className="flex flex-col gap-4 p-6">
        <h2 id={id}>This record has changed</h2>
        <p>{message}</p>
        <p className="text-muted">Reloading shows it as it is now; what you typed here is not kept.</p>
        <div className="flex flex-wrap justify-end gap-2">
          <Button onClick={() => setClosed(true)}>Keep my text for now</Button>
          {reloadButton}
        </div>
      </div>
    </dialog>
  );
}

/** The refusal of a correction: a dialog when the record changed meanwhile (409). */
export function SaveError({ error }: { error: ApiError | null }) {
  return error?.status === 409 ? <Conflict message={error.message} /> : <FormError error={error} />;
}
