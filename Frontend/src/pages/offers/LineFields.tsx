import type { Named } from "../../api/types";
import { lineRules } from "../../lib/rules";
import { useLiveErrors } from "../../lib/useLiveErrors";
import { Select, TextArea, TextField } from "../../components/ui/fields";

export interface LineValues {
  category: string;
  nature: string;
  quantity: string;
  description: string;
  properties: string;
}

export const EMPTY_LINE: LineValues = { category: "", nature: "", quantity: "", description: "", properties: "" };

export const isFilled = (line: LineValues) => Object.values(line).some((value) => value.trim() !== "");

interface Props {
  value: LineValues;
  onChange: (value: LineValues) => void;
  categories: Named[];
  errors: (name: keyof LineValues) => string[] | undefined;
}

/** The fields of one line of an offer (new offer, added line, corrected line). */
export function LineFields({ value, onChange, categories, errors: server }: Props) {
  const live = useLiveErrors(lineRules, value, (name) => server(name as keyof LineValues));
  const errors = live.errors;
  const set = (name: keyof LineValues) => (event: { target: { value: string } }) => {
    live.touch(name);
    onChange({ ...value, [name]: event.target.value });
  };
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <Select label="Category" empty="Choose…" options={categories.map((c) => ({ value: c.id, label: c.name }))} value={value.category} onChange={set("category")} errors={errors("category")} />
      <TextField label="Nature" value={value.nature} onChange={set("nature")} errors={errors("nature")} />
      <TextField label="Quantity" type="number" min={1} inputMode="numeric" value={value.quantity} onChange={set("quantity")} errors={errors("quantity")} />
      <div className="sm:col-span-3">
        <TextField label="Description" value={value.description} onChange={set("description")} errors={errors("description")} />
      </div>
      <div className="sm:col-span-3">
        <TextArea label="Properties" hint='One per line, written "name: value" (width: 1.2).' value={value.properties} onChange={set("properties")} errors={errors("properties")} />
      </div>
    </div>
  );
}
