import { useEffect, useRef, useState } from "react";
import { prefersReducedMotion } from "./motion";

export function useCountUp(value: number) {
  const [shown, setShown] = useState(value);
  const previous = useRef(value);

  useEffect(() => {
    if (prefersReducedMotion()) {
      previous.current = value;
      setShown(value);
      return;
    }
    const from = previous.current;
    const started = performance.now();
    let frame = 0;
    const step = (now: number) => {
      const progress = Math.min((now - started) / 400, 1);
      setShown(Math.round(from + (value - from) * progress));
      if (progress < 1) frame = requestAnimationFrame(step);
      else previous.current = value;
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [value]);

  return shown;
}
