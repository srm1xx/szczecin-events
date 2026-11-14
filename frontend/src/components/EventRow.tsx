import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import type { EventSummary } from "../api/client";
import { categoryName, formatPrice, formatTime, localDate } from "../lib/format";
import { Thumb } from "./Thumb";

export function PriceCell({ event }: { event: EventSummary }) {
  const { t, i18n } = useTranslation();
  const price = formatPrice(event, i18n.language);
  if (price === null) return <span className="pill accent">{t("events.free")}</span>;
  if (price === undefined) return <span className="dash" aria-label={t("event.priceUnknown")}>—</span>;
  return <span className="num">{price}</span>;
}

/** One row of the agenda. `day` is the local day the row is listed under. */
export function EventRow({ event, day, withDate = false }: { event: EventSummary; day: string; withDate?: boolean }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const startDay = localDate(event.starts_at);
  const endDay = event.ends_at ? localDate(event.ends_at) : startDay;
  const ongoing = startDay < day;
  const shortDate = (iso: string) =>
    new Intl.DateTimeFormat(lang === "en" ? "en-GB" : "pl-PL", {
      timeZone: "Europe/Warsaw",
      day: "numeric",
      month: "short",
    }).format(new Date(iso));

  const meta = [
    event.venue?.name ?? event.location_raw,
    categoryName(event.category, lang),
    endDay !== startDay && event.ends_at ? t("events.until", { date: shortDate(event.ends_at) }) : null,
  ].filter(Boolean);

  return (
    <Link to={`/events/${event.id}`} className="event-row">
      <span className={ongoing ? "event-time ongoing" : "event-time num"}>
        {withDate && <span className="event-date">{shortDate(ongoing ? `${day}T12:00:00Z` : event.starts_at)}</span>}
        {ongoing ? t("events.ongoing") : formatTime(event.starts_at, lang)}
      </span>
      <Thumb event={event} size={56} />
      <span className="event-main">
        <span className="event-title">{event.title}</span>
        <span className="event-meta">{meta.join(" · ")}</span>
      </span>
      <span className="event-price">
        <PriceCell event={event} />
      </span>
    </Link>
  );
}
