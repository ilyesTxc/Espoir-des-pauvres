import { useCallback, useEffect, useRef, useState } from "react";
import { useBlocker } from "react-router";

export function useUnsavedWarning(when: boolean) {
  const [released, setReleased] = useState(false);
  const releasedRef = useRef(false);
  const shouldBlock = useCallback(() => when && !releasedRef.current, [when]);
  const blocker = useBlocker(shouldBlock);

  useEffect(() => {
    if (!when || released) return;
    const preventLeaving = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", preventLeaving);
    return () => window.removeEventListener("beforeunload", preventLeaving);
  }, [when, released]);

  const release = useCallback(() => {
    releasedRef.current = true;
    setReleased(true);
  }, []);
  return { blocker, release };
}

export function reloadPage() {
  window.location.reload();
}
