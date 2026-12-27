import { RefreshCw } from "lucide-react";
import type { ApiError } from "../../api/client";
import { Button } from "./Button";

/** After a refused save (409: the record changed meanwhile), reads the page again. */
export function ReloadOnConflict({ error }: { error: ApiError | null }) {
  if (error?.status !== 409) return null;
  return (
    <Button className="self-start" onClick={() => window.location.reload()}>
      <RefreshCw aria-hidden className="size-4" /> Reload
    </Button>
  );
}
