/**
 * Offers received and items redistributed, month by month: two bars a month, a legend, the values
 * on hover or keyboard focus, and the same figures as a table for screen readers.
 */
import { useState } from "react";
import type { Monthly } from "../../api/types";

const SERIES = [
  { key: "offers", label: "Offers received", fill: "fill-series-1", swatch: "bg-series-1" },
  { key: "redistributed", label: "Items redistributed", fill: "fill-series-2", swatch: "bg-series-2" },
] as const;

const HEIGHT = 160;
const SLOT = 48;
const BAR = 16;

/** A bar from the baseline with its top corners rounded. */
function bar(x: number, height: number) {
  const r = Math.min(4, height);
  return `M${x} ${HEIGHT}v${r - height}q0 ${-r} ${r} ${-r}h${BAR - 2 * r}q${r} 0 ${r} ${r}V${HEIGHT}z`;
}

export function MonthlyChart({ months }: { months: Monthly["months"] }) {
  const [active, setActive] = useState<number | null>(null);
  const highest = Math.max(1, ...months.flatMap((m) => [m.offers, m.redistributed]));
  const chosen = months.find((m) => m.month === active);
  return (
    <figure className="flex flex-col gap-3">
      <ul className="flex flex-wrap gap-x-5">
        {SERIES.map((series) => (
          <li key={series.key} className="flex items-center gap-2">
            <span aria-hidden className={`size-3 rounded-sm ${series.swatch}`} />
            {series.label}
          </li>
        ))}
      </ul>
      {/* One line, kept when empty, so that the page does not move. */}
      <p aria-live="polite" className="min-h-7 font-semibold">
        {chosen ? `${chosen.name}: ${chosen.offers} offers received, ${chosen.redistributed} items redistributed` : `Highest month: ${highest}`}
      </p>
      <div className="max-w-2xl">
        <svg viewBox={`0 0 ${months.length * SLOT} ${HEIGHT + 22}`} style={{ maxWidth: months.length * SLOT * 1.5 }} className="w-full" role="group" aria-label="Chart by month">
          <line x1="0" x2={months.length * SLOT} y1={HEIGHT} y2={HEIGHT} className="stroke-control" />
          {months.map((m, index) => (
            <g
              key={m.month}
              tabIndex={0}
              role="img"
              aria-label={`${m.name}: ${m.offers} offers received, ${m.redistributed} items redistributed`}
              onMouseEnter={() => setActive(m.month)}
              onMouseLeave={() => setActive(null)}
              onFocus={() => setActive(m.month)}
              onBlur={() => setActive(null)}
              transform={`translate(${index * SLOT} 0)`}
            >
              <rect width={SLOT} height={HEIGHT} className={active === m.month ? "fill-surface-2" : "fill-transparent"} />
              {SERIES.map((series, position) =>
                m[series.key] > 0 ? (
                  <path key={series.key} d={bar(7 + position * (BAR + 2), (m[series.key] / highest) * (HEIGHT - 8))} className={series.fill} />
                ) : null,
              )}
              <text x={SLOT / 2} y={HEIGHT + 16} textAnchor="middle" className="fill-muted text-xs">
                {m.name.slice(0, 3)}
              </text>
            </g>
          ))}
        </svg>
      </div>
      {/* The wrapper is hidden, not the table: a table ignores a width of 1 px. */}
      <div className="sr-only">
      <table>
        <caption>Offers received and items redistributed by month</caption>
        <thead>
          <tr>
            <th scope="col">Month</th>
            {SERIES.map((s) => (
              <th key={s.key} scope="col">{s.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {months.map((m) => (
            <tr key={m.month}>
              <th scope="row">{m.name}</th>
              <td>{m.offers}</td>
              <td>{m.redistributed}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </figure>
  );
}
