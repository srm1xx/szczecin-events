import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { calendarUrl, getEvent, getEvents } from "../api/client";
import { EventRow, PriceCell } from "../components/EventRow";
import { BackIcon, CalendarIcon, ExternalIcon } from "../components/icons";
import { Thumb } from "../components/Thumb";
import { categoryName, formatDateTime, localDate, todayLocal } from "../lib/format";

export default function EventPage() {
  const { id = "" } = useParams();
  const { t, i18n } = useTranslation();
  const lang = i18n.language;

  const event = useQuery({ queryKey: ["event", id], queryFn: () => getEvent(id) });
  const venueId = event.data?.venue?.id;
  const sameVenue = useQuery({
    queryKey: ["events", "venue", venueId],
    queryFn: () => getEvents({ venueId }, {}, 1, 6),
    enabled: Boolean(venueId),
  });

  const back = (
    <Link to="/" className="back">
      <BackIcon />
      {t("event.back")}
    </Link>
  );

  if (event.isPending) {
    return (
      <>
        {back}
        <div className="event-head" aria-busy="true">
          <span className="skeleton" style={{ width: 112, height: 112 }} />
          <div style={{ display: "grid", gap: 10 }}>
            <span className="skeleton" style={{ height: 32, width: "50%" }} />
            <span className="skeleton" style={{ height: 16, width: "35%" }} />
          </div>
        </div>
      </>
    );
  }
  if (event.isError || !event.data) {
    return (
      <>
        {back}
        <div className="panel state">{t("event.notFound")}</div>
      </>
    );
  }

  const e = event.data;
  const place = e.venue?.name ?? e.location_raw;
  const multiDay = e.ends_at && localDate(e.ends_at) !== localDate(e.starts_at);
  const others = (sameVenue.data?.items ?? []).filter((other) => other.id !== e.id).slice(0, 5);
  const primarySource = e.sources[0];

  return (
    <>
      {back}
      <header className="event-head">
        <Thumb event={e} size={112} />
        <div>
          <h1>{e.title}</h1>
          <p className="sub">
            {[formatDateTime(e.starts_at, lang), place].filter(Boolean).join(" · ")}
          </p>
          <div className="actions">
            {primarySource && (
              <a className="btn primary" href={primarySource.url} target="_blank" rel="noreferrer">
                {t("event.openSource")}
                <ExternalIcon />
              </a>
            )}
            <a className="btn" href={calendarUrl(e.id)} download>
              <CalendarIcon />
              {t("event.addToCalendar")}
            </a>
          </div>
        </div>
      </header>

      <div className="detail-stack">
        <section className="panel facts-panel" aria-label={t("event.details")}>
          <dl className="facts">
            <div>
              <dt>{t("event.when")}</dt>
              <dd>
                {formatDateTime(e.starts_at, lang)}
                {multiDay && e.ends_at && (
                  <span className="sub">{t("event.until", { date: formatDateTime(e.ends_at, lang) })}</span>
                )}
              </dd>
            </div>
            {place && (
              <div>
                <dt>{t("event.where")}</dt>
                <dd>
                  {place}
                  {e.venue?.address && <span className="sub">{e.venue.address}</span>}
                </dd>
              </div>
            )}
            <div>
              <dt>{t("event.price")}</dt>
              <dd>
                {e.is_free || e.price_min != null ? (
                  <PriceCell event={e} />
                ) : (
                  <span className="dash">{t("event.priceUnknown")}</span>
                )}
              </dd>
            </div>
            {e.category && (
              <div>
                <dt>{t("event.category")}</dt>
                <dd>{categoryName(e.category, lang)}</dd>
              </div>
            )}
            <div>
              <dt>{t("event.sources")}</dt>
              <dd>
                {e.sources.map((source) => (
                  <span key={source.url} className="sub">
                    <a href={source.url} target="_blank" rel="noreferrer">
                      {source.source_name}
                    </a>
                  </span>
                ))}
              </dd>
            </div>
            <div>
              <dt>{t("event.method")}</dt>
              <dd>{t(`event.methods.${e.extraction_method}`)}</dd>
            </div>
          </dl>
        </section>

        <section className="panel">
          <header>
            <h2>{t("event.description")}</h2>
          </header>
          {e.description ? (
            <p className="description" lang={e.lang ?? undefined}>
              {e.description}
            </p>
          ) : (
            <p className="description none">{t("event.noDescription")}</p>
          )}
        </section>

        {e.venue && (
          <section className="panel">
            <header>
              <h2>{t("event.moreAt", { venue: e.venue.name })}</h2>
              {others.length > 0 && (
                <Link className="card-link" to={`/?venue=${e.venue.id}`}>
                  {t("event.viewAll")}
                </Link>
              )}
            </header>
            {sameVenue.isPending ? (
              <span className="skeleton" style={{ display: "block", height: 56 }} />
            ) : others.length ? (
              others.map((other) => {
                const start = localDate(other.starts_at);
                return (
                  <EventRow
                    key={other.id}
                    event={other}
                    day={start < todayLocal() ? todayLocal() : start}
                    withDate
                  />
                );
              })
            ) : (
              <div className="empty">{t("event.noMoreAt")}</div>
            )}
          </section>
        )}
      </div>
    </>
  );
}
