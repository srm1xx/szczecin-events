import { useQueries } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { getEvents } from "../api/client";
import { localDate, todayLocal } from "../lib/format";
import { EventCard } from "./EventRow";

const TOP_CATEGORIES = ["koncert", "teatr", "wystawa", "film", "dzieci", "sport", "impreza"] as const;
const PER_CATEGORY = 4;

/** SeatGeek-style blocks: a few upcoming events with photos for each main category. */
export function CategoryTops() {
  const { t } = useTranslation();
  const queries = useQueries({
    queries: TOP_CATEGORIES.map((slug) => ({
      queryKey: ["events", "top", slug],
      queryFn: async () => {
        const page = await getEvents({ category: [slug], withImage: true }, {}, 1, 16);
        const today = todayLocal();
        const soon = page.items.filter((event) => localDate(event.starts_at) >= today);
        return { ...page, items: (soon.length ? soon : page.items).slice(0, PER_CATEGORY) };
      },
      staleTime: 60_000,
    })),
  });

  const blocks = TOP_CATEGORIES.map((slug, index) => ({
    slug,
    events: queries[index].data?.items ?? [],
    pending: queries[index].isPending,
  })).filter((block) => block.pending || block.events.length > 0);

  if (blocks.length === 0) return null;

  return (
    <section className="category-tops" aria-labelledby="tops-title">
      <div className="wrap">
        <div className="tops-intro">
          <h2 id="tops-title">{t("home.byCategory")}</h2>
          <p>{t("home.byCategorySub")}</p>
        </div>
        {blocks.map((block) => (
          <div key={block.slug} className="top-block">
            <div className="top-head">
              <h3>{t(`tabs.${block.slug}`)}</h3>
              <Link to={`/?cat=${block.slug}`}>{t("home.seeAll")}</Link>
            </div>
            <div className="cards">
              {block.pending
                ? Array.from({ length: PER_CATEGORY }, (_, i) => (
                    <span key={i} className="card">
                      <span className="card-media" />
                    </span>
                  ))
                : block.events.map((event, index) => (
                    <EventCard key={event.id} event={event} index={index} />
                  ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
