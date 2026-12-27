import { Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { useApi } from "../../api/hooks";
import type { ItemRow, Lookups, Page } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ErrorBanner, Skeleton } from "../../components/ui/feedback";
import { Select, TextField } from "../../components/ui/fields";
import { ItemTable } from "../../components/ui/ItemTable";
import { Card, PageHeader } from "../../components/ui/layout";
import { Pagination } from "../../components/ui/Pagination";

interface Property {
  name: string;
  operator: string;
  value: string;
}

// The operators of the search service; it refuses any other one.
const OPERATORS = ["=", "<", ">", "<=", ">="];
const EMPTY: Property = { name: "", operator: "=", value: "" };

/** The property rows of the address, written as the search form of the server reads them. */
function readProperties(params: URLSearchParams): Property[] {
  const total = Number(params.get("p-TOTAL_FORMS") ?? 0);
  return Array.from({ length: total }, (_, index) => ({
    name: params.get(`p-${index}-name`) ?? "",
    operator: params.get(`p-${index}-operator`) ?? "=",
    value: params.get(`p-${index}-value`) ?? "",
  }));
}

function writeSearch(category: string, keywords: string, properties: Property[]) {
  const filled = properties.filter((property) => property.name.trim());
  const params = new URLSearchParams({ category, keywords, "p-TOTAL_FORMS": String(filled.length), "p-INITIAL_FORMS": "0" });
  filled.forEach((property, index) => {
    params.set(`p-${index}-name`, property.name.trim());
    params.set(`p-${index}-operator`, property.operator);
    params.set(`p-${index}-value`, property.value);
  });
  return params;
}

export function SearchPage() {
  const [params, setParams] = useSearchParams();
  const lookups = useApi<Lookups>("lookups/");
  const searched = params.has("p-TOTAL_FORMS");
  const results = useApi<Page<ItemRow>>(`search/?${params}`, { enabled: searched });
  const [category, setCategory] = useState(params.get("category") ?? "");
  const [keywords, setKeywords] = useState(params.get("keywords") ?? "");
  const [properties, setProperties] = useState<Property[]>(() => {
    const rows = readProperties(params);
    return rows.length ? rows : [EMPTY];
  });
  const set = (index: number, name: keyof Property, value: string) =>
    setProperties(properties.map((row, i) => (i === index ? { ...row, [name]: value } : row)));
  const send = (event: FormEvent) => {
    event.preventDefault();
    setParams(writeSearch(category, keywords, properties));
  };

  return (
    <>
      <PageHeader title="Search" />
      <Card title="Criteria">
        <form role="search" onSubmit={send} className="flex flex-col gap-4" noValidate>
          <div className="grid gap-4 sm:grid-cols-2">
            <Select
              label="Category"
              empty="Every category"
              hint="Its subcategories are included."
              options={(lookups.data?.categories ?? []).map((c) => ({ value: c.id, label: c.name }))}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            />
            <TextField label="Keywords" value={keywords} onChange={(e) => setKeywords(e.target.value)} />
          </div>
          {properties.map((row, index) => (
            <fieldset key={index} className="grid gap-3 sm:grid-cols-[2fr_1fr_2fr]">
              <legend className="sr-only">Property {index + 1}</legend>
              <TextField label="Property" value={row.name} onChange={(e) => set(index, "name", e.target.value)} />
              <Select label="Operator" options={OPERATORS.map((o) => ({ value: o, label: o }))} value={row.operator} onChange={(e) => set(index, "operator", e.target.value)} />
              <TextField label="Value" value={row.value} onChange={(e) => set(index, "value", e.target.value)} />
            </fieldset>
          ))}
          <div className="flex flex-wrap gap-3">
            <Button onClick={() => setProperties([...properties, EMPTY])}>
              <Plus aria-hidden className="size-4" /> Add a property
            </Button>
            <Button type="submit" variant="primary">
              Search
            </Button>
          </div>
        </form>
      </Card>
      {searched && (
        <section aria-label="Results" aria-live="polite" className="flex flex-col gap-4">
          <h2>Results</h2>
          {results.error ? (
            <ErrorBanner message={results.error.message} />
          ) : !results.data ? (
            <Skeleton />
          ) : (
            <>
              <ItemTable caption="Items found" rows={results.data.results} empty="No item found" withPlace />
              <Pagination page={results.data.page} pages={results.data.pages} count={results.data.count} />
            </>
          )}
        </section>
      )}
    </>
  );
}
