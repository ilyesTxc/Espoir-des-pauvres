import { useState } from "react";
import { useApi } from "../../api/hooks";
import type { StatisticsYears } from "../../api/types";
import { DownloadLink } from "../../components/ui/Button";
import { QueryView } from "../../components/ui/feedback";
import { Select } from "../../components/ui/fields";
import { Card, PageHeader } from "../../components/ui/layout";
import { AdminNav } from "./AdminNav";

export function AnnualReport() {
  const years = useApi<StatisticsYears>("statistics/years/");
  const [chosen, setChosen] = useState("");
  return (
    <>
      <PageHeader title="Annual report" />
      <AdminNav />
      <QueryView query={years}>
        {(data) => {
          const year = chosen || String(data.years[0]);
          return (
            <Card>
              <div className="max-w-40">
                <Select label="Year" options={data.years.map((y) => ({ value: y, label: String(y) }))} value={year} onChange={(e) => setChosen(e.target.value)} />
              </div>
              <div>
                <DownloadLink href={`/api/administration/annual-report/?year=${year}`}>Print the annual report (PDF)</DownloadLink>
              </div>
            </Card>
          );
        }}
      </QueryView>
    </>
  );
}
