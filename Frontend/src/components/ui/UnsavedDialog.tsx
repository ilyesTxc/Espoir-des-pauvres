import type { Blocker } from "react-router";
import { ConfirmDialog } from "./ConfirmDialog";

export function UnsavedDialog({ blocker }: { blocker: Blocker }) {
  return (
    <ConfirmDialog
      open={blocker.state === "blocked"}
      title="Leave without saving?"
      confirmLabel="Leave the page"
      onConfirm={() => blocker.proceed?.()}
      onClose={() => blocker.reset?.()}
    >
      What you typed is not saved yet.
    </ConfirmDialog>
  );
}
