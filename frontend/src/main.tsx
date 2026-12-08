import "@fontsource-variable/plus-jakarta-sans";
import "@fontsource-variable/manrope";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import App from "./App.tsx";
import { PreferencesProvider } from "./lib/preferences.tsx";
import "./index.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <PreferencesProvider>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </PreferencesProvider>
  </StrictMode>
);
