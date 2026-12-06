import type { Category, EventSummary } from "../api/client";

export const TIME_ZONE = "Europe/Warsaw";

const localeOf = (lang: string) => (lang === "en" ? "en-GB" : "pl-PL");

/** "2026-11-14" for an instant, as the calendar date in Szczecin. */
export function localDate(iso: string | Date): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(typeof iso === "string" ? new Date(iso) : iso);
  return parts;
}

export const todayLocal = () => localDate(new Date());

/** Bounds of a Szczecin calendar day as ISO instants, for the API's from/to. */
export function dayBounds(day: string): { from: string; to: string } {
  const offset = warsawOffset(new Date(`${day}T12:00:00Z`));
  return { from: `${day}T00:00:00${offset}`, to: `${day}T23:59:59${offset}` };
}

function warsawOffset(at: Date): string {
  const name = new Intl.DateTimeFormat("en-US", { timeZone: TIME_ZONE, timeZoneName: "longOffset" })
    .formatToParts(at)
    .find((part) => part.type === "timeZoneName")?.value;
  const match = name?.match(/GMT([+-]\d{2}:\d{2})/);
  return match ? match[1] : "+01:00";
}

export function addDays(day: string, days: number): string {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

export const DATE_PRESETS = ["today", "tomorrow", "weekend", "week"] as const;
export type DatePreset = (typeof DATE_PRESETS)[number];

/** The API's from/to for a date chip, in Szczecin's calendar. */
export function presetRange(preset: DatePreset | null): { from?: string; to?: string } {
  if (!preset) return {};
  const today = todayLocal();
  const span = (first: string, last: string) => ({ from: dayBounds(first).from, to: dayBounds(last).to });
  switch (preset) {
    case "today":
      return span(today, today);
    case "tomorrow":
      return span(addDays(today, 1), addDays(today, 1));
    case "week":
      return span(today, addDays(today, 6));
    case "weekend": {
      const weekday = new Date(`${today}T12:00:00Z`).getUTCDay(); // 0 = Sunday
      if (weekday === 0) return span(today, today);
      if (weekday === 6) return span(today, addDays(today, 1));
      return span(addDays(today, 6 - weekday), addDays(today, 7 - weekday));
    }
  }
}

export const googleMapsUrl = (lat: number, lng: number) =>
  `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`;
export const googleDirectionsUrl = (lat: number, lng: number) =>
  `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;

export function formatShortDate(iso: string, lang: string): string {
  return new Intl.DateTimeFormat(localeOf(lang), { timeZone: TIME_ZONE, day: "numeric", month: "short" }).format(
    new Date(iso),
  );
}

export function formatWeekday(iso: string, lang: string): string {
  return new Intl.DateTimeFormat(localeOf(lang), { timeZone: TIME_ZONE, weekday: "short" }).format(new Date(iso));
}

export function formatTime(iso: string, lang: string): string {
  return new Intl.DateTimeFormat(localeOf(lang), { timeZone: TIME_ZONE, hour: "2-digit", minute: "2-digit" }).format(
    new Date(iso),
  );
}

/** "sobota, 14 listopada" for a local calendar day. */
export function formatDayLong(day: string, lang: string): string {
  return new Intl.DateTimeFormat(localeOf(lang), {
    timeZone: "UTC",
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(new Date(`${day}T12:00:00Z`));
}

export function formatDayShort(day: string, lang: string): { weekday: string; day: string; month: string } {
  const date = new Date(`${day}T12:00:00Z`);
  const fmt = (options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(localeOf(lang), { timeZone: "UTC", ...options }).format(date);
  return { weekday: fmt({ weekday: "short" }), day: fmt({ day: "numeric" }), month: fmt({ month: "short" }) };
}

export function formatDateTime(iso: string, lang: string): string {
  return new Intl.DateTimeFormat(localeOf(lang), {
    timeZone: TIME_ZONE,
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

/** True when the event is stored at local midnight — used for exhibitions without a clock time. */
export function isMidnightLocal(iso: string): boolean {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-GB", {
      timeZone: TIME_ZONE,
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(new Date(iso))
      .filter((part) => part.type === "hour" || part.type === "minute")
      .map((part) => [part.type, part.value]),
  );
  return parts.hour === "00" && parts.minute === "00";
}

export function formatDateLong(iso: string, lang: string): string {
  return new Intl.DateTimeFormat(localeOf(lang), {
    timeZone: TIME_ZONE,
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(iso));
}

/** Card/list one-liner: hides 00:00 and prefers a date range for multi-day entries. */
export function formatListWhen(startsAt: string, endsAt: string | null | undefined, lang: string): string {
  const startDay = localDate(startsAt);
  const endDay = endsAt ? localDate(endsAt) : startDay;
  const multi = Boolean(endsAt && endDay !== startDay);
  const untimed = isMidnightLocal(startsAt) && (!endsAt || isMidnightLocal(endsAt));

  if (multi && untimed) {
    return `${formatShortDate(startsAt, lang)} – ${formatShortDate(endsAt!, lang)}`;
  }
  if (untimed) return formatShortDate(startsAt, lang);
  if (multi) {
    return `${formatShortDate(startsAt, lang)}, ${formatTime(startsAt, lang)} – ${formatShortDate(endsAt!, lang)}`;
  }
  return `${formatShortDate(startsAt, lang)}, ${formatTime(startsAt, lang)}`;
}

/** Detail-page schedule: date-only for all-day spans, otherwise date+time (and a plain end date). */
export function formatSchedule(
  startsAt: string,
  endsAt: string | null | undefined,
  lang: string,
): { primary: string; until: string | null } {
  const multi = Boolean(endsAt && localDate(endsAt) !== localDate(startsAt));
  const untimed = isMidnightLocal(startsAt) && (!endsAt || isMidnightLocal(endsAt));

  if (multi && untimed) {
    return {
      primary: `${formatDateLong(startsAt, lang)} – ${formatDateLong(endsAt!, lang)}`,
      until: null,
    };
  }
  if (untimed) return { primary: formatDateLong(startsAt, lang), until: null };
  return {
    primary: formatDateTime(startsAt, lang),
    until: multi && endsAt ? formatDateLong(endsAt, lang) : null,
  };
}

export function formatStamp(iso: string, lang: string): string {
  const sameDay = localDate(iso) === todayLocal();
  if (isMidnightLocal(iso)) {
    return sameDay ? formatShortDate(iso, lang) : formatShortDate(iso, lang);
  }
  const time = formatTime(iso, lang);
  if (sameDay) return time;
  return `${new Intl.DateTimeFormat(localeOf(lang), { timeZone: TIME_ZONE, day: "numeric", month: "short" }).format(new Date(iso))}, ${time}`;
}

export function formatPrice(event: Pick<EventSummary, "is_free" | "price_min" | "price_max">, lang: string) {
  if (event.is_free) return null;
  if (event.price_min == null) return undefined;
  const number = new Intl.NumberFormat(localeOf(lang), { maximumFractionDigits: 2 });
  const low = number.format(event.price_min);
  const high = event.price_max != null && event.price_max !== event.price_min ? number.format(event.price_max) : null;
  return high ? `${low}–${high} zł` : `${low} zł`;
}

export const categoryName = (category: Category | null, lang: string) =>
  category ? (lang === "en" ? category.name_en : category.name_pl) : null;

export function monogram(name: string): string {
  const words = name
    .replace(/[„”"«»]/g, "")
    .split(/\s+/)
    .filter((word) => /^[\p{L}\d]/u.test(word) && !/^(im\.|w|i|na|pw\.)$/i.test(word));
  return words
    .slice(0, 2)
    .map((word) => word[0])
    .join("")
    .toUpperCase();
}
