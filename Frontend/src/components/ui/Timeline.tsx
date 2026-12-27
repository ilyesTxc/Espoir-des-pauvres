import { ArrowRightLeft, BadgeCheck, Bookmark, BookmarkX, CircleDot, LogOut, PackagePlus, Store, Undo2 } from "lucide-react";
import type { ItemDetail } from "../../api/types";
import { formatDateTime } from "../../lib/format";
import { useReveal } from "../../lib/useReveal";
import { Badge } from "./feedback";

type Event = ItemDetail["history"][number];

// One icon per kind of history entry (HistoryEventType).
const ICONS: Record<string, typeof CircleDot> = {
  CONFIRMATION: BadgeCheck,
  ENTERED_STOCK: PackagePlus,
  MOVED: ArrowRightLeft,
  RESERVED: Bookmark,
  RELEASED: BookmarkX,
  SENT_TO_CONSIGNMENT: Store,
  LEFT: LogOut,
  TAKEN_BACK: Undo2,
};

function Entry({ event }: { event: Event }) {
  const { ref, shown } = useReveal<HTMLLIElement>();
  const Icon = ICONS[event.kind] ?? CircleDot;
  const answer = event.confirmation;
  return (
    <li ref={ref} className={`reveal relative pb-6 last:pb-0 ${shown ? "reveal-shown" : ""}`}>
      <span aria-hidden className="absolute top-0 -left-[2.3rem] flex size-8 items-center justify-center rounded-full border-2 border-surface bg-primary text-on-primary">
        <Icon className="size-4" />
      </span>
      <p className="font-semibold">{event.type}</p>
      <p>{event.description}</p>
      <p className="text-muted">
        <time dateTime={event.date_time}>{formatDateTime(event.date_time)}</time>
        {event.by && ` · ${event.by}`}
      </p>
      {answer && (
        <div role="group" aria-label="Confirmation" className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-line p-3">
          <span>
            {answer.party}: {answer.name}
          </span>
          <Badge status={answer.status} />
          {answer.answered_at && <span className="text-muted">answered {formatDateTime(answer.answered_at)}</span>}
          {answer.reason && <span className="basis-full">Reason: {answer.reason}</span>}
        </div>
      )}
    </li>
  );
}

/** The history of an item, oldest first, each entry appearing as it is reached. */
export function Timeline({ events }: { events: Event[] }) {
  return (
    <ol className="ml-4 flex flex-col border-l-2 border-control pl-6">
      {events.map((event) => (
        <Entry key={event.id} event={event} />
      ))}
    </ol>
  );
}
