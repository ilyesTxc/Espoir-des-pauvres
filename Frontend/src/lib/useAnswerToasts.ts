import { useEffect, useRef } from "react";
import type { Confirmation } from "../api/types";
import { useToast } from "../components/ui/toast";

export function useAnswerToasts(confirmations: Confirmation[]) {
  const toast = useToast();
  const previous = useRef<Map<number, string> | null>(null);

  useEffect(() => {
    const current = new Map(confirmations.map((confirmation) => [confirmation.id, confirmation.status.value]));
    if (previous.current) {
      confirmations.forEach((confirmation) => {
        const before = previous.current?.get(confirmation.id);
        const status = confirmation.status.value;
        if (before === "PENDING" && (status === "CONFIRMED" || status === "REFUSED")) {
          const outcome = status === "CONFIRMED" ? "confirmed" : "refused";
          toast(`The ${confirmation.party.toLowerCase()} ${outcome}`);
        }
      });
    }
    previous.current = current;
  }, [confirmations, toast]);
}
