import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";

import {
  calendarUrl,
  type EventDetail,
  type EventSummary,
  getEvent,
  getEvents,
  getSimilar,
  saveEvent,
  unsaveEvent,
} from "../api/client";
import { EventCard, usePriceLabel } from "../components/EventRow";
import { BackIcon, CalendarIcon, ExternalIcon, PinIcon, RouteIcon } from "../components/icons";
import { Description } from "../components/Description";
import { Media } from "../components/Media";
import { VenueMap } from "../components/VenueMap";
import { useAuth } from "../lib/auth";
import { categoryName, formatSchedule, googleDirectionsUrl, googleMapsUrl } from "../lib/format";

export default function EventPage() {
  const { id = "" } = useParams();
  const { t, i18n } = useTranslation();
  const lang = i18n.language;

  const event = useQuery({ queryKey: ["event", id], queryFn: () => getEvent(id) });
  const venueId = event.data?.venue?.id;
  const sameVenue = useQuery({
    queryKey: ["events", "venue", venueId],
    queryFn: () => getEvents({ venueId }, {}, 1, 5),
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
      <div className="wrap">
        {back}
        <div className="event-top" aria-busy="true">
          <span className="skeleton" style={{ aspectRatio: "4 / 3" }} />
          <div style={{ display: "grid", gap: 16 }}>
            <span className="skeleton" style={{ height: 48, width: "80%" }} />
            <span className="skeleton" style={{ height: 24, width: "50%" }} />
          </div>
        </div>
      </div>
    );
  }
  if (event.isError || !event.data) {
    return (
      <div className="wrap">
        {back}
        <div className="state">{t("event.notFound")}</div>
      </div>
    );
  }

  const e = event.data;
  return <EventView event={e} back={back} others={(sameVenue.data?.items ?? []).filter((o) => o.id !== e.id).slice(0, 4)} lang={lang} />;
}

function EventView({
  event: e,
  back,
  others,
  lang,
}: {
  event: EventDetail;
  back: ReactNode;
  others: EventSummary[];
  lang: string;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user, savedIds, setSaved } = useAuth();
  const { label: price } = usePriceLabel(e);
  const place = e.venue?.name ?? e.location_raw;
  const schedule = formatSchedule(e.starts_at, e.ends_at, lang);
  const source = e.sources[0];
  const located = e.venue && e.venue.lat != null && e.venue.lng != null ? e.venue : null;
  const saved = savedIds.has(e.id);
  const similar = useQuery({
    queryKey: ["similar", e.id],
    queryFn: () => getSimilar(e.id, 8),
  });
  const toggleSave = useMutation({
    mutationFn: async () => {
      if (!user) {
        navigate(`/login?next=/events/${e.id}`);
        return;
      }
      if (saved) {
        await unsaveEvent(e.id);
        setSaved(e.id, false);
      } else {
        await saveEvent(e.id);
        setSaved(e.id, true);
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["saved"] });
      queryClient.invalidateQueries({ queryKey: ["feed"] });
    },
  });

  return (
    <div className="wrap">
      {back}
      <section className="event-top">
        <div className="event-media">
          <Media event={e} eager />
        </div>
        <div className="event-intro">
          <h1>{e.title}</h1>
          <p className="event-when">
            {schedule.primary}
            {schedule.until && ` – ${schedule.until}`}
          </p>
          {place && (
            <p className="event-where">
              {[place, e.venue?.address].filter(Boolean).join(", ")}
            </p>
          )}
          <div className="event-actions">
            {source && (
              <a className="btn primary" href={source.url} target="_blank" rel="noreferrer">
                {price ? `${t("event.openSource")} · ${price}` : t("event.openSource")}
                <ExternalIcon />
              </a>
            )}
            <button type="button" className={saved ? "btn ink" : "btn"} onClick={() => toggleSave.mutate()} disabled={toggleSave.isPending}>
              {saved ? t("event.unsave") : t("event.save")}
            </button>
            <a className="btn" href={calendarUrl(e.id)} download>
              <CalendarIcon />
              {t("event.addToCalendar")}
            </a>
          </div>
        </div>
      </section>

      <section className="event-body">
        <div>
          <h2>{t("event.description")}</h2>
          {e.description_blocks.length > 0 ? (
            <Description blocks={e.description_blocks} lang={e.lang} />
          ) : (
            <p className="description none">{t("event.noDescription")}</p>
          )}
          <dl className="facts">
            {e.description_note && (
              <div>
                <dt>{t("event.details")}</dt>
                <dd>{e.description_note}</dd>
              </div>
            )}
            <div>
              <dt>{t("event.when")}</dt>
              <dd>
                {schedule.primary}
                {schedule.until && <span className="sub">{t("event.until", { date: schedule.until })}</span>}
              </dd>
            </div>
            <div>
              <dt>{t("event.price")}</dt>
              <dd>{price ?? <span className="dash">{t("event.priceUnknown")}</span>}</dd>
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
                {e.sources.map((s) => (
                  <span key={s.url} className="sub">
                    <a href={s.url} target="_blank" rel="noreferrer">
                      {s.source_name}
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
        </div>

        {place && (
          <aside className="where-card" aria-labelledby="where-title">
            {located && (
              <VenueMap pins={[{ venue: located, count: 1 }]} showCounts={false} label={t("map.label")} />
            )}
            <div className="where-text">
              <h2 id="where-title" className="visually-hidden">
                {t("event.where")}
              </h2>
              <strong>{place}</strong>
              {e.venue?.address && <span className="muted">{e.venue.address}, Szczecin</span>}
            </div>
            {located && (
              <div className="where-links">
                <a className="btn ink" href={googleDirectionsUrl(located.lat!, located.lng!)} target="_blank" rel="noreferrer">
                  <RouteIcon />
                  {t("map.directions")}
                </a>
                <a className="btn" href={googleMapsUrl(located.lat!, located.lng!)} target="_blank" rel="noreferrer">
                  <PinIcon />
                  Google Maps
                </a>
              </div>
            )}
          </aside>
        )}
      </section>

      {(similar.data?.length ?? 0) > 0 && (
        <section className="more" aria-labelledby="similar-title">
          <div className="more-head">
            <h2 id="similar-title">{t("event.similar")}</h2>
          </div>
          <div className="cards">
            {similar.data!.map((other, index) => (
              <EventCard key={other.id} event={other} index={index} onGround />
            ))}
          </div>
        </section>
      )}

      {e.venue && others.length > 0 && (
        <section className="more" aria-labelledby="more-title">
          <div className="more-head">
            <h2 id="more-title">{t("event.moreAt", { venue: e.venue.name })}</h2>
            <Link to={`/?venue=${e.venue.id}`}>{t("event.viewAll")}</Link>
          </div>
          <div className="cards">
            {others.map((other, index) => (
              <EventCard key={other.id} event={other} index={index} onGround />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
