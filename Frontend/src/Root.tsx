import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { OfflineBanner } from "./components/ui/OfflineBanner";
import { ToastProvider } from "./components/ui/toast";

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // One retry when the server cannot be reached; an answer such as 404 is final.
        retry: (count, error) => (error as { status?: number }).status === 0 && count < 1,
        // No background requests: they would keep the one-hour session open for ever.
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
      },
    },
  });
}

export function Providers({ children, client }: { children: ReactNode; client?: QueryClient }) {
  const [queryClient] = useState(() => client ?? createQueryClient());
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <OfflineBanner />
        {children}
      </ToastProvider>
    </QueryClientProvider>
  );
}
