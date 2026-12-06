import { authToken } from "../lib/authToken";

export type Category = { slug: string; name_pl: string; name_en: string };
export type Venue = {
  id: string;
  name: string;
  address: string | null;
  city: string;
  lat: number | null;
  lng: number | null;
};
export type VenuePin = { venue: Venue; count: number };
export type DateRange = { from?: string; to?: string };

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

export type DescriptionBlock = {
  type: "paragraph" | "heading" | "list" | "note";
  text: string | null;
  items: string[];
};

export type EventDetail = EventSummary & {
  description: string | null;
  description_blocks: DescriptionBlock[];
  description_note: string | null;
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
  withImage?: boolean;
};

export type UserProfile = {
  category_slugs: string[];
  price_max: number | null;
  free_only: boolean;
  updated_at: string;
};

export type User = {
  id: string;
  email: string;
  display_name: string | null;
  locale: string;
  role: string;
  profile: UserProfile;
};

export type TokenOut = { access_token: string; token_type: string };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (!headers.has("Content-Type") && init?.body) headers.set("Content-Type", "application/json");
  const token = authToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`/api${path}`, { ...init, headers });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

function filterParams(filters: EventFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.q && filters.q.trim().length >= 2) params.set("q", filters.q.trim());
  filters.category?.forEach((slug) => params.append("category", slug));
  if (filters.free) params.set("free", "true");
  if (filters.venueId) params.set("venue_id", filters.venueId);
  if (filters.withImage) params.set("with_image", "true");
  return params;
}

function rangeParams(filters: EventFilters, range: DateRange): URLSearchParams {
  const params = filterParams(filters);
  if (range.from) params.set("from", range.from);
  if (range.to) params.set("to", range.to);
  return params;
}

export function getEvents(filters: EventFilters, range: DateRange, page: number, pageSize = 50): Promise<EventPage> {
  const params = rangeParams(filters, range);
  params.set("page", String(page));
  params.set("page_size", String(pageSize));
  return request(`/events?${params}`);
}

export const getVenuePins = (filters: EventFilters, range: DateRange) =>
  request<VenuePin[]>(`/events/venues?${rangeParams(filters, range)}`);

export function getDayCounts(filters: EventFilters, days = 14): Promise<DayCount[]> {
  const params = filterParams(filters);
  params.set("days", String(days));
  return request(`/events/days?${params}`);
}

export const getMeta = () => request<{ city: string; scrape_interval_hours: number }>("/meta");
export const getEvent = (id: string) => request<EventDetail>(`/events/${id}`);
export const getSimilar = (id: string, limit = 8) =>
  request<EventSummary[]>(`/events/${id}/similar?limit=${limit}`);
export const calendarUrl = (id: string) => `/api/events/${id}/calendar.ics`;
export const getCategories = () => request<Category[]>("/categories");
export const getSources = () => request<Source[]>("/sources");
export const runSource = (id: string) => request<{ status: string }>(`/sources/${id}/run`, { method: "POST" });

export const register = (email: string, password: string, display_name?: string) =>
  request<TokenOut>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password, display_name, locale: "pl" }),
  });

export const login = (email: string, password: string) =>
  request<TokenOut>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

export const getMe = () => request<User>("/auth/me");

export const updateProfile = (body: {
  category_slugs?: string[];
  price_max?: number | null;
  free_only?: boolean;
  display_name?: string;
  locale?: string;
}) => request<User>("/me/profile", { method: "PUT", body: JSON.stringify(body) });

export const getFeed = (limit = 40) => request<EventSummary[]>(`/me/feed?limit=${limit}`);
export const getSaved = (page = 1, pageSize = 40) =>
  request<EventPage>(`/me/saved?page=${page}&page_size=${pageSize}`);
export const getSavedIds = async () => (await request<{ event_ids: string[] }>("/me/saved/ids")).event_ids;

export const saveEvent = (id: string) =>
  request<void>(`/me/events/${id}/interactions`, {
    method: "POST",
    body: JSON.stringify({ type: "save" }),
  });

export const unsaveEvent = (id: string) => request<void>(`/me/events/${id}/save`, { method: "DELETE" });

export type SourceQuality = {
  source_id: string;
  source_name: string;
  parser_key: string;
  events: number;
  with_description: number;
  with_image: number;
  with_price: number;
  with_coords: number;
  last_run_at: string | null;
  last_run_status: string | null;
};

export type Stats = {
  generated_at: string;
  events_total: number;
  events_upcoming: number;
  with_description: number;
  with_image: number;
  with_price: number;
  with_coords: number;
  with_embedding: number;
  sources: SourceQuality[];
};

export const getStats = () => request<Stats>("/stats");

export type AssistantStatus = { enabled: boolean; model: string | null };
export type AssistantAnswer = { enabled: boolean; answer: string | null; events: EventSummary[] };

export const getAssistantStatus = () => request<AssistantStatus>("/assistant/status");
export const askAssistant = (question: string) =>
  request<AssistantAnswer>("/assistant/ask", {
    method: "POST",
    body: JSON.stringify({ question }),
  });
