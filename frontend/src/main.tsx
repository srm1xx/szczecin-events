import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router-dom";

import App from "./App";
import "./i18n";
import EventPage from "./pages/EventPage";
import EventsPage from "./pages/EventsPage";
import SourcesPage from "./pages/SourcesPage";
import "./site.css";

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 60_000, retry: 1, refetchOnWindowFocus: false } },
});

function RouteError() {
  return (
    <div className="wrap state" role="alert">
      <p>Coś poszło nie tak. Something went wrong.</p>
      <a className="btn ink" href="/">
        Szczecin Events
      </a>
    </div>
  );
}

const router = createBrowserRouter([
  {
    element: <App />,
    errorElement: <RouteError />,
    children: [
      { path: "/", element: <EventsPage /> },
      { path: "/events/:id", element: <EventPage /> },
      { path: "/sources", element: <SourcesPage /> },
    ],
  },
]);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
