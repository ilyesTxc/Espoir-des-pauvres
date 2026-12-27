import { TextArea, TextField } from "../../components/ui/fields";
import { donorRules } from "../../lib/rules";
import { useLiveErrors } from "../../lib/useLiveErrors";

export interface Donor {
  name: string;
  phone: string;
  address: string;
  email: string;
}

interface Props {
  value: Donor;
  onChange: (value: Donor) => void;
  errors: (name: keyof Donor) => string[] | undefined;
}

export function DonorFields({ value, onChange, errors: server }: Props) {
  const live = useLiveErrors(donorRules, value, (name) => server(name as keyof Donor));
  const errors = live.errors;
  const set = (name: keyof Donor) => (event: { target: { value: string } }) => {
    live.touch(name);
    onChange({ ...value, [name]: event.target.value });
  };
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <TextField label="Donor's name" value={value.name} onChange={set("name")} errors={errors("name")} />
      <TextField label="Phone" type="tel" value={value.phone} onChange={set("phone")} errors={errors("phone")} />
      <TextField label="Email" type="email" value={value.email} onChange={set("email")} errors={errors("email")} />
      <TextArea label="Address" value={value.address} onChange={set("address")} errors={errors("address")} />
    </div>
  );
}
