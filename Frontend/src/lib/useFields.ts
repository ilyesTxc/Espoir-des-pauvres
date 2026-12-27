import { useRef, useState, type FormEvent } from "react";

export function useFields<T extends object>(initial: T) {
  const initialValues = useRef(initial);
  const [values, setValues] = useState(initial);

  function set<K extends keyof T>(name: K, value: T[K]) {
    setValues((current) => ({ ...current, [name]: value }));
  }

  function bind(name: keyof T) {
    return {
      value: String(values[name] ?? ""),
      onChange: (event: { target: { value: string } }) => set(name, event.target.value as T[keyof T]),
    };
  }

  function onSubmit(callback: (values: T) => unknown) {
    return (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      callback(values);
    };
  }

  function reset() {
    setValues(initialValues.current);
  }

  return { values, set, bind, onSubmit, reset };
}
