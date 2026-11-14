import { useQueries } from "@tanstack/react-query";
import { useState, type CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { type EventSummary, getEvents } from "../api/client";
import { localDate, todayLocal } from "../lib/format";
import { useMediaQuery } from "../lib/useMediaQuery";
import { ChevronLeft, ChevronRight } from "./icons";
import { Media } from "./Media";

const TOP_CATEGORIES = ["koncert", "sport", "teatr", "film", "dzieci", "wystawa", "impreza"] as const;
const PER_PAGE = 3;
const FETCH = 9;

/** SeatGeek-style rows: photo cards with title under the image, pager per category. */
export function CategoryTops() {
  const { t } = useTranslation();
  const queries = useQueries({
    queries: TOP_CATEGORIES.map((slug) => ({
      queryKey: ["events", "top", slug],
      queryFn: async () => {
        const page = await getEvents({ category: [slug], withImage: true }, {}, 1, 24);
        const today = todayLocal();
        const soon = page.items.filter((event) => localDate(event.starts_at) >= today);
        return (soon.length ? soon : page.items).slice(0, FETCH);
      },
      staleTime: 60_000,
    })),
  });

  const blocks = TOP_CATEGORIES.map((slug, index) => ({
    slug,
    events: queries[index].data ?? [],
    pending: queries[index].isPending,
  })).filter((block) => block.pending || block.events.length > 0);

  if (blocks.length === 0) return null;

  return (
    <section className="category-tops" aria-label={t("home.byCategory")}>
      <div className="wrap">
        {blocks.map((block) => (
          <CategoryRow key={block.slug} slug={block.slug} events={block.events} pending={block.pending} />
        ))}
      </div>
    </section>
  );
}

function CategoryRow({
  slug,
  events,
  pending,
}: {
  slug: (typeof TOP_CATEGORIES)[number];
  events: EventSummary[];
  pending: boolean;
}) {
  const { t } = useTranslation();
  const phone = useMediaQuery("(max-width: 720px)");
  const [page, setPage] = useState(0);
  const pages = Math.max(1, Math.ceil(events.length / PER_PAGE));
  const shown = phone ? events : events.slice(page * PER_PAGE, (page + 1) * PER_PAGE);

  return (
    <div className="top-block">
      <div className="top-head">
        <h2>{t("home.topCategory", { category: t(`tabs.${slug}`) })}</h2>
        <div className="top-tools">
          <Link to={`/?cat=${slug}`}>{t("home.seeAll")}</Link>
          {pages > 1 && !phone && (
            <div className="pager">
              <button
                type="button"
                aria-label={t("home.prev")}
                disabled={page === 0}
                onClick={() => setPage((p) => p - 1)}
              >
                <ChevronLeft />
              </button>
              <span className="count num">{t("home.pager", { page: page + 1, pages })}</span>
              <button
                type="button"
                aria-label={t("home.next")}
                disabled={page >= pages - 1}
                onClick={() => setPage((p) => p + 1)}
              >
                <ChevronRight />
              </button>
            </div>
          )}
        </div>
      </div>
      <div className="top-cards">
        {pending
          ? Array.from({ length: PER_PAGE }, (_, i) => (
              <span key={i} className="top-card">
                <span className="card-media" />
              </span>
            ))
          : shown.map((event, index) => (
              <Link
                key={`${page}-${event.id}`}
                to={`/events/${event.id}`}
                className="top-card"
                style={{ "--i": index } as CSSProperties}
              >
                <span className="card-media">
                  <Media event={event} eager={index < 3} />
                </span>
                <span className="top-card-title">{event.title}</span>
              </Link>
            ))}
      </div>
    </div>
  );
}
