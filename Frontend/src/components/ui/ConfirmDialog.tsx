import { useEffect, useId, useRef, type ReactNode } from "react";
import type { ApiError } from "../../api/client";
import { Button } from "./Button";
import { FormError } from "./feedback";

interface Props {
  open: boolean;
  title: string;
  children: ReactNode;
  confirmLabel: string;
  pending?: boolean;
  error?: ApiError | null;
  onConfirm: () => void;
  onClose: () => void;
}

/** Asked before what cannot be undone. A native modal dialog: focus kept inside, Escape closes. */
export function ConfirmDialog({ open, title, children, confirmLabel, pending, error = null, onConfirm, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog?.open) dialog?.showModal();
    if (!open && dialog?.open) dialog.close();
  }, [open]);
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby={id} className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-xl border border-line bg-surface p-0 text-text backdrop:bg-black/60">
      {open && (
        <div className="flex flex-col gap-4 p-6">
          <h2 id={id}>{title}</h2>
          <div>{children}</div>
          <FormError error={error} />
          <div className="flex flex-wrap justify-end gap-2">
            <Button onClick={onClose}>Cancel</Button>
            <Button variant="danger" pending={pending} onClick={onConfirm}>
              {confirmLabel}
            </Button>
          </div>
        </div>
      )}
    </dialog>
  );
}
