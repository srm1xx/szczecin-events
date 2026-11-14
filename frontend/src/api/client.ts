export type Category = { slug: string; name_pl: string; name_en: string };
export type Venue = { id: string; name: string; address: string | null; city: string };

export type EventSummary = {
  id: string;
  title: string;
  starts_at: string;
  ends_at: string | null;
  venue: Venue | null;
  location_raw: string | null;
  category: Category | null;
  price_min: number | null;
  price_max: number | null;
  is_free: boolean | null;
  currency: string;
  image_url: string | null;
};

export type EventDetail = EventSummary & {
  description: string | null;
  lang: string | null;
  extraction_method: "api" | "jsonld" | "parser" | "llm" | "manual";
  sources: { source_name: string; url: string }[];
};

export type EventPage = { items: EventSummary[]; total: number; page: number; page_size: number };
export type DayCount = { date: string; count: number };

export type ScrapeRun = {
  id: string;
  source_id: string;
  status: "running" | "success" | "failed";
  started_at: string;
  finished_at: string | null;
  pages_fetched: number;
  new_events: number;
  error: string | null;
};

export type Source = {
  id: string;
  name: string;
  base_url: string;
  parser_key: string;
  crawl_delay_ms: number;
  active: boolean;
  last_run_at: string | null;
  upcoming_events: number;
  last_run: ScrapeRun | null;
};

export type EventFilters = {
  q?: string;
  category?: string[];
  free?: boolean;
  venueId?: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
  return response.json();
}

function filterParams(filters: EventFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.q && filters.q.trim().length >= 2) params.set("q", filters.q.trim());
  filters.category?.forEach((slug) => params.append("category", slug));
  if (filters.free) params.set("free", "true");
  if (filters.venueId) params.set("venue_id", filters.venueId);
  return params;
}

export function getEvents(
  filters: EventFilters,
  range: { from?: string; to?: string },
  page: number,
  pageSize = 50,
): Promise<EventPage> {
  const params = filterParams(filters);
  if (range.from) params.set("from", range.from);
  if (range.to) params.set("to", range.to);
  params.set("page", String(page));
  params.set("page_size", String(pageSize));
  return request(`/events?${params}`);
}

export function getDayCounts(filters: EventFilters, days = 14): Promise<DayCount[]> {
  const params = filterParams(filters);
  params.set("days", String(days));
  return request(`/events/days?${params}`);
}

export const getMeta = () => request<{ city: string; scrape_interval_hours: number }>("/meta");
export const getEvent = (id: string) => request<EventDetail>(`/events/${id}`);
export const calendarUrl = (id: string) => `/api/events/${id}/calendar.ics`;
export const getCategories = () => request<Category[]>("/categories");
export const getSources = () => request<Source[]>("/sources");
export const runSource = (id: string) => request<{ status: string }>(`/sources/${id}/run`, { method: "POST" });
