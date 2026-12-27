import { useEffect } from "react";

export function useDebounced(value: string, callback: () => void, delay = 300) {
  useEffect(() => {
    const timer = window.setTimeout(callback, delay);
    return () => window.clearTimeout(timer);
  }, [value, callback, delay]);
}
