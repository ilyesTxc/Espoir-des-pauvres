import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";

type Tone = "success" | "error";

const ToastContext = createContext<(message: string, tone?: Tone) => void>(() => {});

export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<{ id: number; message: string; tone: Tone }[]>([]);
  const next = useRef(0);
  const show = useCallback((message: string, tone: Tone = "success") => {
    const id = ++next.current;
    setToasts((list) => [...list, { id, message, tone }]);
    window.setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), 6000);
  }, []);
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div role="status" aria-live="polite" className="fixed right-4 bottom-4 left-4 z-50 flex flex-col items-end gap-2 sm:left-auto">
        {toasts.map((toast) => (
          <p key={toast.id} className={`flex max-w-md items-start gap-2 rounded-lg border bg-surface px-4 py-3 shadow-lg ${toast.tone === "error" ? "border-danger" : "border-success"}`}>
            {toast.tone === "error" ? (
              <AlertTriangle aria-hidden className="mt-0.5 size-5 shrink-0 text-danger" />
            ) : (
              <CheckCircle2 aria-hidden className="mt-0.5 size-5 shrink-0 text-success" />
            )}
            {toast.message}
          </p>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
