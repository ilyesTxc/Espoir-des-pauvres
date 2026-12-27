import { useState } from "react";

type Values = Record<string, string>;
type Rules<T extends object> = Partial<Record<keyof T, (value: string, values: Values) => string[]>>;

export function useLiveErrors<T extends object>(
  rules: Rules<T>,
  values: T,
  serverErrors: (name: keyof T) => string[] | undefined,
) {
  const [touched, setTouched] = useState<Set<keyof T>>(() => new Set());
  const touch = (name: keyof T) => setTouched((current) => new Set(current).add(name));
  const errors = (name: keyof T) => {
    const server = serverErrors(name) ?? [];
    if (!touched.has(name)) return server.length ? server : undefined;
    const value = String((values as Record<keyof T, unknown>)[name] ?? "");
    const live = rules[name]?.(value, values as Values) ?? [];
    const combined = [...new Set([...live, ...server])];
    return combined.length ? combined : undefined;
  };
  return { errors, touch };
}
