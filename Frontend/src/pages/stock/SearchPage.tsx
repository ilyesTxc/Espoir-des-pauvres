import { Plus, X } from "lucide-react";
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
import { useDebounced } from "../../lib/useDebounced";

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

interface Criteria {
  category: string;
  keywords: string;
  place: string;
  status: string;
  properties: Property[];
}

function writeSearch({ category, keywords, place, status, properties }: Criteria) {
  const filled = properties.filter((property) => property.name.trim());
  const params = new URLSearchParams({ category, keywords, "p-TOTAL_FORMS": String(filled.length), "p-INITIAL_FORMS": "0" });
  if (place) params.set("place", place);
  if (status) params.set("status", status);
  filled.forEach((property, index) => {
    params.set(`p-${index}-name`, property.name.trim());
    params.set(`p-${index}-operator`, property.operator);
    params.set(`p-${index}-value`, property.value);
  });
  return params;
}

/** A filter in use, removed with one press. */
function Chip({ label, onRemove }: { label: string; onRemove: () => void }) {
  return (
    <li>
      <button type="button" onClick={onRemove} aria-label={`Remove the filter ${label}`} className="inline-flex min-h-11 items-center gap-2 rounded-full border border-primary bg-surface px-4 font-semibold text-primary hover:bg-surface-2">
        {label}
        <X aria-hidden className="size-4" />
      </button>
    </li>
  );
}

function Search() {
  const [params, setParams] = useSearchParams();
  const lookups = useApi<Lookups>("lookups/");
  const searched = params.has("p-TOTAL_FORMS");
  const results = useApi<Page<ItemRow>>(`search/?${params}`, { enabled: searched });
  const [criteria, setCriteria] = useState<Criteria>(() => {
    const rows = readProperties(params);
    return {
      category: params.get("category") ?? "",
      keywords: params.get("keywords") ?? "",
      place: params.get("place") ?? "",
      status: params.get("status") ?? "",
      properties: rows.length ? rows : [EMPTY],
    };
  });
  const { category, keywords, place, status, properties } = criteria;
  const change = (part: Partial<Criteria>) => setCriteria({ ...criteria, ...part });
  const set = (index: number, name: keyof Property, value: string) =>
    change({ properties: properties.map((row, i) => (i === index ? { ...row, [name]: value } : row)) });
  // While typing, a property counts once it has a name and a value. The address is replaced, not
  // stacked: it can be shared or reloaded, and Back leaves the search.
  const typed = { ...criteria, properties: properties.filter((row) => row.name.trim() && row.value.trim()) };
  useDebounced(writeSearch(typed).toString(), () => setParams(writeSearch(typed), { replace: true }));
  const send = (event: FormEvent) => {
    event.preventDefault();
    setParams(writeSearch(criteria));
  };

  const name = (list: { id: number; name: string }[] | undefined, id: string) => list?.find((x) => String(x.id) === id)?.name ?? "…";
  const remove = (part: Partial<Criteria>) => {
    change(part);
    setParams(writeSearch({ ...typed, ...part }), { replace: true });
  };
  const chips = [
    category && { label: `Category: ${name(lookups.data?.categories, category)}`, off: { category: "" } },
    place && { label: `Place: ${name(lookups.data?.storage_places, place)}`, off: { place: "" } },
    status && { label: `Status: ${lookups.data?.item_statuses.find((s) => s.value === status)?.label ?? "…"}`, off: { status: "" } },
  ].filter((chip) => !!chip);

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
              onChange={(e) => change({ category: e.target.value })}
            />
            <TextField label="Keywords" value={keywords} onChange={(e) => change({ keywords: e.target.value })} />
            <Select
              label="Place"
              empty="Every place"
              options={(lookups.data?.storage_places ?? []).map((x) => ({ value: x.id, label: x.name }))}
              value={place}
              onChange={(e) => change({ place: e.target.value })}
            />
            <Select label="Status" empty="Every status" options={lookups.data?.item_statuses ?? []} value={status} onChange={(e) => change({ status: e.target.value })} />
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
            <Button onClick={() => change({ properties: [...properties, EMPTY] })}>
              <Plus aria-hidden className="size-4" /> Add a property
            </Button>
            <Button type="submit" variant="primary">
              Search
            </Button>
          </div>
        </form>
      </Card>
      {chips.length > 0 && (
        <ul aria-label="Filters in use" className="flex flex-wrap gap-2">
          {chips.map((chip) => (
            <Chip key={chip.label} label={chip.label} onRemove={() => remove(chip.off)} />
          ))}
        </ul>
      )}
      {searched && (
        <section aria-label="Results" aria-live="polite" className="flex flex-col gap-4">
          <h2>Results</h2>
          {results.error ? (
            <ErrorBanner message={results.error.message} />
          ) : !results.data ? (
            <Skeleton />
          ) : (
            <>
              <ItemTable caption="Items found" rows={results.data.results} empty="No item found" next={{ label: "Start a new search", to: "/app/search?new=1" }} withPlace />
              <Pagination page={results.data.page} pages={results.data.pages} count={results.data.count} />
            </>
          )}
        </section>
      )}
    </>
  );
}

export function SearchPage() {
  const [params] = useSearchParams();
  // "Start a new search" empties the form as well as the address.
  return <Search key={params.has("new") ? "new" : "search"} />;
}
