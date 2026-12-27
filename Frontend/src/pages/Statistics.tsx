import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useApi } from "../api/hooks";
import type { Behind, Statistics as Figures, StatisticsYears } from "../api/types";
import { BarChart } from "../components/ui/BarChart";
import { Button, DownloadLink } from "../components/ui/Button";
import { DataTable } from "../components/ui/DataTable";
import { EmptyState, ErrorBanner, QueryView, Skeleton } from "../components/ui/feedback";
import { Checkbox, Select } from "../components/ui/fields";
import { Card, PageHeader } from "../components/ui/layout";

function Print({ year, parts }: { year: number; parts: StatisticsYears["parts"] }) {
  const [chosen, setChosen] = useState(parts.map((part) => part.key));
  const query = new URLSearchParams({ year: String(year), sent: "1" });
  chosen.forEach((key) => query.append("parts", key));
  return (
    <Card title="Print">
      <fieldset>
        <legend className="font-semibold">Parts to print</legend>
        <div className="flex flex-wrap gap-x-5">
          {parts.map((part) => (
            <Checkbox
              key={part.key}
              label={part.title}
              checked={chosen.includes(part.key)}
              onChange={(e) => setChosen(e.target.checked ? [...chosen, part.key] : chosen.filter((key) => key !== part.key))}
            />
          ))}
        </div>
      </fieldset>
      {chosen.length > 0 ? (
        <div>
          <DownloadLink href={`/api/statistics/pdf/?${query}`}>Print the chosen parts (PDF)</DownloadLink>
        </div>
      ) : (
        <p className="text-muted">Choose at least one part to print.</p>
      )}
    </Card>
  );
}

/** The offers, items or redistributions counted by one bar. */
function BehindBar({ query, onClose }: { query: string; onClose: () => void }) {
  const [page, setPage] = useState(1);
  const list = useApi<Behind>(`statistics/details/?${query}&page=${page}`);
  if (list.error) return <ErrorBanner message={list.error.message} />;
  if (!list.data) return <Skeleton rows={3} />;
  const { title, results, count, pages } = list.data;
  return (
    <section aria-label={`List: ${title}`} aria-live="polite" className="expand flex flex-col gap-3 rounded-lg border border-control p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">
          {title}: {count}
        </h3>
        <Button onClick={onClose}>Close the list</Button>
      </div>
      {results.length === 0 ? (
        <EmptyState next={{ label: "Record a new offer", to: "/app/offers/new" }}>Nothing behind this figure.</EmptyState>
      ) : (
        <ul className="list-enter flex flex-col gap-1">
          {results.map((entry) => (
            <li key={entry.link}>
              <Link className="link" to={entry.link}>{entry.title}</Link> <span className="text-muted">{entry.detail}</span>
            </li>
          ))}
        </ul>
      )}
      {pages > 1 && (
        <div className="flex items-center gap-3">
          <Button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
          <span>
            Page {page} of {pages}
          </span>
          <Button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
        </div>
      )}
    </section>
  );
}

function Section({ year, section }: { year: number; section: Figures["sections"][number] }) {
  const [row, setRow] = useState<number | null>(null);
  return (
    <Card title={section.title}>
      <div className="grid gap-6 lg:grid-cols-2">
        <DataTable
          caption={section.title}
          columns={section.headers.map((header, index) => ({
            header,
            numeric: index > 0,
            cell: (cells: (string | number)[]) => cells[index],
          }))}
          rows={section.rows}
          rowKey={(cells) => String(cells[0])}
          empty="No data for this year."
          next={{ label: "Record a new offer", to: "/app/offers/new" }}
        />
        {section.bars.length > 0 && <BarChart bars={section.bars} selected={row} onSelect={section.clickable ? (index) => setRow(index === row ? null : index) : undefined} />}
      </div>
      {row !== null && <BehindBar key={row} query={`year=${year}&section=${section.key}&row=${row}`} onClose={() => setRow(null)} />}
    </Card>
  );
}

function Year({ year, parts }: { year: number; parts: StatisticsYears["parts"] }) {
  const figures = useApi<Figures>(`statistics/?year=${year}`);
  return (
    <QueryView query={figures}>
      {(data) => (
        <>
          <Print year={data.year} parts={parts} />
          {data.sections.map((section) => (
            <Section key={section.key} year={data.year} section={section} />
          ))}
        </>
      )}
    </QueryView>
  );
}

export function Statistics() {
  const [params, setParams] = useSearchParams();
  const years = useApi<StatisticsYears>("statistics/years/");
  return (
    <>
      <PageHeader title="Statistics" />
      <QueryView query={years}>
        {(data) => {
          const year = Number(params.get("year")) || data.years[0];
          return (
            <>
              <div className="max-w-40">
                <Select label="Year" options={data.years.map((y) => ({ value: y, label: String(y) }))} value={year} onChange={(e) => setParams({ year: e.target.value })} />
              </div>
              <Year key={year} year={year} parts={data.parts} />
            </>
          );
        }}
      </QueryView>
    </>
  );
}
