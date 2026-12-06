import type { TFunction } from "i18next";
import type { CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import type { EventSummary } from "../api/client";
import {
  categoryName,
  formatListWhen,
  formatPrice,
  formatShortDate,
  formatTime,
  formatWeekday,
  isMidnightLocal,
  localDate,
} from "../lib/format";
import { Media } from "./Media";

/** "od 40 zł", "40 zł", "Wstęp wolny", or null when the source gives no price. */
export function usePriceLabel(event: EventSummary): { label: string | null; free: boolean } {
  const { t, i18n } = useTranslation();
  const price = formatPrice(event, i18n.language);
  if (price === null) return { label: t("list.free"), free: true };
  if (price === undefined) return { label: null, free: false };
  const ranged = event.price_max != null && event.price_max !== event.price_min;
  return { label: ranged ? t("list.from", { price: price.split("–")[0] + " zł" }) : price, free: false };
}

function untilLabel(event: EventSummary, lang: string, t: TFunction) {
  if (!event.ends_at || localDate(event.ends_at) === localDate(event.starts_at)) return null;
  return t("list.until", { date: formatShortDate(event.ends_at, lang) });
}

function rowDateLabel(event: EventSummary, lang: string, t: TFunction) {
  const ongoing = localDate(event.starts_at) < todaySafe();
  const until = untilLabel(event, lang, t);
  const multi = Boolean(until);
  const untimed = isMidnightLocal(event.starts_at) && (!event.ends_at || isMidnightLocal(event.ends_at));

  if (ongoing && multi) {
    return (
      <>
        <strong>{t("list.ongoing")}</strong>
        <span>{until}</span>
      </>
    );
  }
  if (multi && untimed) {
    return (
      <>
        <strong>{formatShortDate(event.starts_at, lang)}</strong>
        <span>{until}</span>
      </>
    );
  }
  return (
    <>
      <strong>{formatShortDate(event.starts_at, lang)}</strong>
      <span className="num">
        {formatWeekday(event.starts_at, lang)}
        {!untimed && (
          <>
            <span className="sep"> · </span>
            <span className="time">{formatTime(event.starts_at, lang)}</span>
          </>
        )}
      </span>
    </>
  );
}

function todaySafe() {
  return localDate(new Date());
}

/** One line of the listing: the date, the name with its venue, the price as the action. */
export function EventRow({
  event,
  index,
  hot,
  onHover,
}: {
  event: EventSummary;
  index: number;
  hot?: boolean;
  onHover?: (venueId: string | null) => void;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const { label, free } = usePriceLabel(event);
  const ongoing = localDate(event.starts_at) < todaySafe();
  const until = untilLabel(event, lang, t);
  // Keep "until" only in the date column when the event is already running — avoid the grey meta echo.
  const meta = [event.venue?.name ?? event.location_raw, categoryName(event.category, lang), !ongoing ? until : null]
    .filter(Boolean)
    .join(" · ");

  return (
    <Link
      to={`/events/${event.id}`}
      className={hot ? "row is-hot" : "row"}
      style={{ "--i": index } as CSSProperties}
      onMouseEnter={() => onHover?.(event.venue?.id ?? null)}
      onMouseLeave={() => onHover?.(null)}
    >
      <span className="row-date">{rowDateLabel(event, lang, t)}</span>
      <span className="row-main">
        <span className="row-title">{event.title}</span>
        <span className="row-meta">{meta}</span>
      </span>
      <span className={free ? "price-btn free" : label ? "price-btn" : "price-btn quiet"}>
        {label ?? t("list.details")}
      </span>
    </Link>
  );
}

/** A picture-led card, for the hero's row and the venue's other events. */
export function EventCard({ event, index, onGround = false }: { event: EventSummary; index: number; onGround?: boolean }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const { label } = usePriceLabel(event);
  const place = event.venue?.name ?? event.location_raw;
  return (
    <Link
      to={`/events/${event.id}`}
      className={onGround ? "card on-ground" : "card"}
      style={{ "--i": index } as CSSProperties}
    >
      <span className="card-media">
        <Media event={event} eager={index < 4} />
      </span>
      <span className="card-title">{event.title}</span>
      <span className="card-meta">
        {[formatListWhen(event.starts_at, event.ends_at, lang), place].filter(Boolean).join(" · ")}
      </span>
      <span className="card-price">{label ?? t("list.details")}</span>
    </Link>
  );
}
