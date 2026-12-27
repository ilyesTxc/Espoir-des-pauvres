import { useState } from "react";
import { useSearchParams } from "react-router";
import { useApi } from "../api/hooks";
import type { Statistics as Figures, StatisticsYears } from "../api/types";
import { BarChart } from "../components/ui/BarChart";
import { DownloadLink } from "../components/ui/Button";
import { DataTable } from "../components/ui/DataTable";
import { QueryView } from "../components/ui/feedback";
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

function Year({ year, parts }: { year: number; parts: StatisticsYears["parts"] }) {
  const figures = useApi<Figures>(`statistics/?year=${year}`);
  return (
    <QueryView query={figures}>
      {(data) => (
        <>
          <Print year={data.year} parts={parts} />
          {data.sections.map((section) => (
            <Card key={section.key} title={section.title}>
              <div className="grid gap-6 lg:grid-cols-2">
                <DataTable
                  caption={section.title}
                  columns={section.headers.map((header, index) => ({
                    header,
                    numeric: index > 0,
                    cell: (row: (string | number)[]) => row[index],
                  }))}
                  rows={section.rows}
                  rowKey={(row) => String(row[0])}
                  empty="No data for this year."
                />
                {section.bars.length > 0 && <BarChart bars={section.bars} />}
              </div>
            </Card>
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
