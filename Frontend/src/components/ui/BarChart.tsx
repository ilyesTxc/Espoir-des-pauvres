import { useState } from "react";

interface Props {
  bars: { label: string; value: number }[];
  /** With it, each bar is a button that asks for the list behind it. */
  onSelect?: (index: number) => void;
  selected?: number | null;
}

/**
 * Horizontal bars of one measure: one hue, the value written at the end of each bar, so nothing
 * depends on colour. The table of the same figures is beside it for screen readers and exact
 * reading: a drawing that only shows is hidden from them.
 */
export function BarChart({ bars, onSelect, selected = null }: Props) {
  const [hovered, setHovered] = useState<number | null>(null);
  const highest = Math.max(1, ...bars.map((bar) => bar.value));
  const total = bars.reduce((sum, bar) => sum + bar.value, 0);

  const drawing = (bar: Props["bars"][number]) => (
    <>
      <span className="break-words text-left text-muted">{bar.label}</span>
      <span className="flex items-center gap-2 border-l-2 border-control">
        <span className="bar h-4 rounded-r bg-primary" style={{ width: `${(bar.value / highest) * 85}%` }} />
        <span className="font-semibold tabular-nums">{bar.value}</span>
      </span>
    </>
  );
  const row = "grid w-full grid-cols-[minmax(6rem,12rem)_1fr] items-center gap-3";

  return (
    <ul aria-hidden={onSelect ? undefined : true} aria-label={onSelect ? "Bars" : undefined} className="flex flex-col gap-1">
      {bars.map((bar, index) => (
        <li key={bar.label} className="relative" onMouseEnter={() => setHovered(index)} onMouseLeave={() => setHovered(null)}>
          {onSelect ? (
            <button
              type="button"
              aria-label={`${bar.label}: ${bar.value}. Show the list`}
              aria-expanded={selected === index}
              onClick={() => onSelect(index)}
              onFocus={() => setHovered(index)}
              onBlur={() => setHovered(null)}
              className={`${row} min-h-11 rounded-lg px-1 hover:bg-surface-2 aria-expanded:bg-surface-2`}
            >
              {drawing(bar)}
            </button>
          ) : (
            <div className={`${row} min-h-8`}>{drawing(bar)}</div>
          )}
          {hovered === index && (
            <span role="tooltip" className="pointer-events-none absolute -top-7 right-0 z-10 rounded-lg border border-control bg-surface px-2 py-1 text-sm shadow-lg">
              {bar.label}: {bar.value}
              {total > 0 && ` (${Math.round((bar.value / total) * 100)} % of these bars)`}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
