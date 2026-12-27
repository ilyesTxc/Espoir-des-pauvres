import { useApi } from "../../api/hooks";
import type { PublicFigures } from "../../api/types";

const counted = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;

/**
 * The two public counts of the year. Nothing is shown while they are read, when they cannot be,
 * or when there is nothing to count yet.
 */
export function LiveFigures() {
  const { data } = useApi<PublicFigures>("public/figures/");
  if (!data || data.offers + data.redistributed === 0) return null;
  return (
    <section aria-labelledby="figures" className="expand flex flex-col gap-3">
      <h2 id="figures">In {data.year}</h2>
      <ul className="grid gap-4 sm:grid-cols-2">
        {[
          counted(data.offers, "offer received", "offers received"),
          counted(data.redistributed, "item redistributed", "items redistributed"),
        ].map((text) => (
          <li key={text} className="rounded-xl border border-line bg-surface p-4 text-xl font-semibold">
            {text}
          </li>
        ))}
      </ul>
    </section>
  );
}
