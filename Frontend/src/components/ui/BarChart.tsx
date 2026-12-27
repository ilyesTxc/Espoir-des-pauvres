/**
 * Horizontal bars of one measure: one hue, the value written at the end of each bar, so nothing
 * depends on colour. The table of the same figures is beside it for screen readers and exact
 * reading, so the drawing itself is hidden from them.
 */
export function BarChart({ bars }: { bars: { label: string; value: number }[] }) {
  const highest = Math.max(1, ...bars.map((bar) => bar.value));
  return (
    <ul aria-hidden className="flex flex-col gap-2">
      {bars.map((bar) => (
        <li key={bar.label} title={`${bar.label}: ${bar.value}`} className="grid grid-cols-[minmax(6rem,12rem)_1fr] items-center gap-3">
          <span className="break-words text-muted">{bar.label}</span>
          <span className="flex items-center gap-2 border-l-2 border-control">
            <span className="h-4 rounded-r bg-primary" style={{ width: `${(bar.value / highest) * 85}%` }} />
            <span className="font-semibold tabular-nums">{bar.value}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}
