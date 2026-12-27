import { ChevronLeft, ChevronRight } from "lucide-react";
import { useSearchParams } from "react-router";
import { Button } from "./Button";

/** The pages of a list; the page number is in the address (?page=). */
export function Pagination({ page, pages, count }: { page: number; pages: number; count: number }) {
  const [params, setParams] = useSearchParams();
  const go = (to: number) => {
    const next = new URLSearchParams(params);
    next.set("page", String(to));
    setParams(next);
  };
  if (pages <= 1) return <p className="text-muted">{count} in total</p>;
  return (
    <nav aria-label="Pages" className="flex flex-wrap items-center gap-3">
      <Button onClick={() => go(page - 1)} disabled={page <= 1}>
        <ChevronLeft aria-hidden className="size-4" /> Previous
      </Button>
      <span>
        Page {page} of {pages} ({count} in total)
      </span>
      <Button onClick={() => go(page + 1)} disabled={page >= pages}>
        Next <ChevronRight aria-hidden className="size-4" />
      </Button>
    </nav>
  );
}
