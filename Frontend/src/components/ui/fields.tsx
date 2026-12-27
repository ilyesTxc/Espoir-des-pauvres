/** Form controls with a visible label and the errors of the server under them. */

import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

const CONTROL = "w-full min-h-11 rounded-lg border border-control bg-surface px-3 py-2 text-text aria-invalid:border-danger aria-invalid:border-2";

interface Extra {
  label: string;
  errors?: string[];
  hint?: string;
}

function Wrapper({ label, errors, hint, id, required, children }: Extra & { id: string; required?: boolean; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="font-semibold">
        {label}
        {required && <span aria-hidden> *</span>}
      </label>
      {children}
      {hint && <p id={`${id}-hint`} className="text-muted">{hint}</p>}
      {errors && (
        <p id={`${id}-error`} className="font-semibold text-danger">
          {errors.join(" ")}
        </p>
      )}
    </div>
  );
}

function aria(id: string, { errors, hint }: Extra) {
  const described = [hint && `${id}-hint`, errors && `${id}-error`].filter(Boolean).join(" ");
  return { id, "aria-invalid": errors ? true : undefined, "aria-describedby": described || undefined };
}

export function TextField({ label, errors, hint, ...props }: Extra & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} errors={errors} hint={hint} required={props.required}>
      <input {...props} {...aria(id, { label, errors, hint })} className={CONTROL} />
    </Wrapper>
  );
}

export function TextArea({ label, errors, hint, ...props }: Extra & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} errors={errors} hint={hint} required={props.required}>
      <textarea rows={3} {...props} {...aria(id, { label, errors, hint })} className={CONTROL} />
    </Wrapper>
  );
}

interface SelectProps extends Extra, SelectHTMLAttributes<HTMLSelectElement> {
  options: { value: string | number; label: string }[];
  empty?: string;
}

export function Select({ label, errors, hint, options, empty, ...props }: SelectProps) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} errors={errors} hint={hint} required={props.required}>
      <select {...props} {...aria(id, { label, errors, hint })} className={CONTROL}>
        {empty !== undefined && <option value="">{empty}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </Wrapper>
  );
}

export function Checkbox({ label, errors, ...props }: Extra & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div>
      <label className="flex min-h-11 items-center gap-2">
        <input type="checkbox" {...props} {...aria(id, { label, errors })} className="size-5 accent-primary" />
        {label}
      </label>
      {errors && <p id={`${id}-error`} className="font-semibold text-danger">{errors.join(" ")}</p>}
    </div>
  );
}

/** Several choices among a list (carriers, vehicles). */
export function CheckboxGroup({ label, errors, options, value, onChange }: Extra & { options: { id: number; name: string }[]; value: number[]; onChange: (value: number[]) => void }) {
  const id = useId();
  return (
    <fieldset aria-describedby={errors ? `${id}-error` : undefined}>
      <legend className="font-semibold">{label}</legend>
      {options.length === 0 && <p className="text-muted">None recorded yet.</p>}
      <div className="flex flex-wrap gap-x-5">
        {options.map((option) => (
          <Checkbox
            key={option.id}
            label={option.name}
            checked={value.includes(option.id)}
            onChange={(event) => onChange(event.target.checked ? [...value, option.id] : value.filter((v) => v !== option.id))}
          />
        ))}
      </div>
      {errors && <p id={`${id}-error`} className="font-semibold text-danger">{errors.join(" ")}</p>}
    </fieldset>
  );
}
