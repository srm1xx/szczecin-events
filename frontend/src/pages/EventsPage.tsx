import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { type EventFilters, getDayCounts, getEvents, getSources, getVenuePins } from "../api/client";
import { CalendarView, dayFromParams } from "../components/CalendarView";
import { CategoryTops } from "../components/CategoryTops";
import { EventCard, EventRow } from "../components/EventRow";
import { ChevronLeft, ChevronRight, CloseIcon } from "../components/icons";
import { SearchField } from "../components/SearchField";
import { VenueMap } from "../components/VenueMap";
import {
  DATE_PRESETS,
  type DatePreset,
  dayBounds,
  formatShortDate,
  formatStamp,
  localDate,
  presetRange,
  todayLocal,
} from "../lib/format";
import { useMediaQuery } from "../lib/useMediaQuery";

const PAGE_SIZE = 30;
const FEATURED_PER_PAGE = 4;
const TABS = ["koncert", "teatr", "wystawa", "dzieci", "spotkanie", "film", "festiwal", "edukacja", "impreza", "sport", "inne"];
type BrowseView = "list" | "calendar" | "map";

export default function EventsPage() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const [params, setParams] = useSearchParams();
  const [hotVenue, setHotVenue] = useState<string | null>(null);
  const [featuredPage, setFeaturedPage] = useState(0);
  const phone = useMediaQuery("(max-width: 720px)");

  const category = params.get("cat");
  const when = (DATE_PRESETS as readonly string[]).includes(params.get("when") ?? "")
    ? (params.get("when") as DatePreset)
    : null;
  const day = dayFromParams(params);
  const venueId = params.get("venue");
  const q = params.get("q") ?? "";
  const free = params.get("free") === "1";
  const viewParam = params.get("view");
  const view: BrowseView =
    viewParam === "calendar" || viewParam === "map" || viewParam === "list" ? viewParam : "list";

  const filters: EventFilters = useMemo(
    () => ({ q, category: category ? [category] : [], free, venueId: venueId ?? undefined }),
    [q, category, free, venueId],
  );
  const range = useMemo(() => (day ? dayBounds(day) : presetRange(when)), [day, when]);

  const update = (change: (next: URLSearchParams) => void) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        change(next);
        return next;
      },
      { preventScrollReset: true },
    );
  const setParam = (key: string, value: string | null) =>
    update((next) => (value ? next.set(key, value) : next.delete(key)));
  const selectVenue = (id: string) => setParam("venue", id === venueId ? null : id);
  const setView = (next: BrowseView) => setParam("view", next === "list" ? null : next);
  const selectDay = (next: string | null) =>
    update((p) => {
      if (next) {
        p.set("day", next);
        p.delete("when");
      } else {
        p.delete("day");
      }
    });

  const sources = useQuery({ queryKey: ["sources"], queryFn: getSources });
  const upcoming = useQuery({ queryKey: ["events", "total"], queryFn: () => getEvents({}, {}, 1, 1) });
  const featured = useQuery({
    queryKey: ["events", "featured"],
    queryFn: async () => {
      // Prefer not-yet-started events with photos; ongoing exhibitions otherwise float to the top.
      const page = await getEvents({ withImage: true }, {}, 1, 40);
      const today = todayLocal();
      const soon = page.items.filter((event) => localDate(event.starts_at) >= today);
      return { ...page, items: (soon.length >= FEATURED_PER_PAGE ? soon : page.items).slice(0, FEATURED_PER_PAGE * 2) };
    },
  });
  const key = [q, category, free, venueId, when, day];
  const list = useInfiniteQuery({
    queryKey: ["events", "list", ...key],
    queryFn: ({ pageParam }) => getEvents(filters, range, pageParam, PAGE_SIZE),
    initialPageParam: 1,
    getNextPageParam: (last) => (last.page * last.page_size < last.total ? last.page + 1 : undefined),
    placeholderData: keepPreviousData,
  });
  const pins = useQuery({
    queryKey: ["pins", q, category, free, when, day],
    queryFn: () => getVenuePins({ ...filters, venueId: undefined }, range),
    placeholderData: keepPreviousData,
  });
  const dayCounts = useQuery({
    queryKey: ["days", q, category, free, venueId],
    queryFn: () => getDayCounts(filters, 62),
    enabled: view === "calendar" || Boolean(day),
    placeholderData: keepPreviousData,
  });

  const events = list.data?.pages.flatMap((page) => page.items) ?? [];
  const total = list.data?.pages[0]?.total ?? 0;
  const lastCollected = sources.data
    ?.map((s) => s.last_run?.finished_at)
    .filter((v): v is string => Boolean(v))
    .sort()
    .at(-1);
  const featuredItems = featured.data?.items ?? [];
  const featuredPages = Math.max(1, Math.ceil(featuredItems.length / FEATURED_PER_PAGE));
  const shownFeatured = phone
    ? featuredItems
    : featuredItems.slice(featuredPage * FEATURED_PER_PAGE, (featuredPage + 1) * FEATURED_PER_PAGE);
  const venueName = pins.data?.find((p) => p.venue.id === venueId)?.venue.name;
  const hasFilters = Boolean(q || category || free || venueId || when || day);

  const heading = q
    ? t("list.titleSearch", { q })
    : category
      ? t("list.titleCategory", { category: t(`tabs.${category}`) })
      : day
        ? t("list.titleDay", { day: formatShortDate(`${day}T12:00:00Z`, lang) })
        : t("list.title");

  return (
    <>
      <section className="hero">
        <img className="hero-photo" src="/waly-chrobrego.jpg" alt={t("home.photo")} fetchPriority="high" />
        <div className="wrap">
          <h1>{t("home.title")}</h1>
          <p className="hero-sub">
            {upcoming.data && sources.data
              ? [
                  t("home.sub", { count: upcoming.data.total, sources: sources.data.filter((s) => s.active).length }),
                  lastCollected ? t("home.updated", { time: formatStamp(lastCollected, lang) }) : null,
                ]
                  .filter(Boolean)
                  .join(" · ")
              : "\u00a0"}
          </p>
          <SearchField className="hero-search" />

          <section className="featured" aria-labelledby="featured-title">
            <div className="featured-head">
              <h2 id="featured-title">{t("home.featured")}</h2>
              {featuredPages > 1 && (
                <div className="pager">
                  <button
                    type="button"
                    aria-label={t("home.prev")}
                    disabled={featuredPage === 0}
                    onClick={() => setFeaturedPage((p) => p - 1)}
                  >
                    <ChevronLeft />
                  </button>
                  <span className="count num">
                    {t("home.pager", { page: featuredPage + 1, pages: featuredPages })}
                  </span>
                  <button
                    type="button"
                    aria-label={t("home.next")}
                    disabled={featuredPage >= featuredPages - 1}
                    onClick={() => setFeaturedPage((p) => p + 1)}
                  >
                    <ChevronRight />
                  </button>
                </div>
              )}
            </div>
            <div className="cards">
              {featured.isPending
                ? Array.from({ length: FEATURED_PER_PAGE }, (_, i) => (
                    <span key={i} className="card">
                      <span className="card-media" />
                    </span>
                  ))
                : shownFeatured.map((event, index) => (
                    <EventCard key={`${featuredPage}-${event.id}`} event={event} index={index} />
                  ))}
            </div>
          </section>
        </div>
      </section>

      <div className="tabs-bar">
        <div className="wrap">
          <div className="tabs" role="tablist" aria-label={t("event.category")}>
            {[null, ...TABS].map((slug) => (
              <button
                key={slug ?? "all"}
                type="button"
                role="tab"
                aria-selected={category === slug}
                onClick={() => setParam("cat", slug)}
              >
                {slug ? t(`tabs.${slug}`) : t("filters.all")}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="wrap">
        <div className="chips" role="group" aria-label={t("filters.when")}>
          {DATE_PRESETS.map((preset) => (
            <button
              key={preset}
              type="button"
              className="chip"
              aria-pressed={when === preset && !day}
              onClick={() =>
                update((p) => {
                  if (when === preset && !day) p.delete("when");
                  else {
                    p.set("when", preset);
                    p.delete("day");
                  }
                })
              }
            >
              {t(`filters.${preset}`)}
            </button>
          ))}
          <button type="button" className="chip" aria-pressed={free} onClick={() => setParam("free", free ? null : "1")}>
            {t("filters.free")}
          </button>
          {venueId && (
            <button
              type="button"
              className="chip"
              aria-pressed="true"
              aria-label={t("filters.removeVenue")}
              onClick={() => setParam("venue", null)}
            >
              {venueName ?? "…"}
              <CloseIcon />
            </button>
          )}
          {day && (
            <button type="button" className="chip" aria-pressed="true" onClick={() => selectDay(null)}>
              {day}
              <CloseIcon />
            </button>
          )}
        </div>

        <div className="listing" data-view={view}>
          <section className="list-col" aria-labelledby="list-title">
            <div className="listing-head">
              <h2 id="list-title">{heading}</h2>
              <span className="count num">{list.data ? t("list.count", { count: total }) : ""}</span>
              <ViewSwitch view={view} onChange={setView} phone={phone} />
            </div>

            {view === "calendar" && (
              <CalendarView days={dayCounts.data ?? []} selected={day} onSelect={selectDay} />
            )}

            {view !== "map" && (
              <>
                {list.isPending ? (
                  <div aria-busy="true">
                    {Array.from({ length: 8 }, (_, i) => (
                      <div key={i} className="skeleton-row">
                        <span className="skeleton" style={{ height: 36 }} />
                        <span className="skeleton" style={{ height: 36 }} />
                        <span className="skeleton" style={{ height: 40 }} />
                      </div>
                    ))}
                  </div>
                ) : list.isError ? (
                  <div className="state" role="alert">
                    {t("list.error")}
                    <button type="button" className="btn ink" onClick={() => list.refetch()}>
                      {t("list.retry")}
                    </button>
                  </div>
                ) : events.length === 0 ? (
                  <div className="state">
                    {t("list.empty")}
                    {hasFilters && (
                      <button type="button" className="btn ink" onClick={() => setParams(new URLSearchParams())}>
                        {t("filters.clear")}
                      </button>
                    )}
                  </div>
                ) : (
                  <>
                    {events.map((event, index) => (
                      <EventRow
                        key={event.id}
                        event={event}
                        index={index % PAGE_SIZE}
                        hot={Boolean(hotVenue && event.venue?.id === hotVenue)}
                        onHover={setHotVenue}
                      />
                    ))}
                    {list.hasNextPage && (
                      <div className="list-foot">
                        <span className="num">{t("list.shown", { shown: events.length, total })}</span>
                        <button
                          type="button"
                          className="btn ink"
                          disabled={list.isFetchingNextPage}
                          onClick={() => list.fetchNextPage()}
                        >
                          {t("list.more")}
                        </button>
                      </div>
                    )}
                  </>
                )}
              </>
            )}
          </section>

          <aside className="map-card" aria-labelledby="map-title">
            <h2 id="map-title">{t("map.title")}</h2>
            {view === "map" && <ViewSwitch view={view} onChange={setView} phone={phone} inMap />}
            <VenueMap
              pins={pins.data ?? []}
              selectedId={venueId}
              hotId={hotVenue}
              onSelect={selectVenue}
              label={t("map.label")}
            />
            {pins.data && pins.data.length === 0 ? (
              <p className="map-note">{t("map.noPins")}</p>
            ) : (
              <ul className="venues">
                {pins.data?.map((pin) => (
                  <li key={pin.venue.id}>
                    <button
                      type="button"
                      className={hotVenue === pin.venue.id ? "is-hot" : undefined}
                      aria-pressed={venueId === pin.venue.id}
                      onMouseEnter={() => setHotVenue(pin.venue.id)}
                      onMouseLeave={() => setHotVenue(null)}
                      onClick={() => selectVenue(pin.venue.id)}
                    >
                      <span className="dot num">{pin.count}</span>
                      <span className="venue-text">
                        <span className="venue-name">{pin.venue.name}</span>
                        {pin.venue.address && <span className="venue-address">{pin.venue.address}</span>}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>
        </div>
      </div>

      {!category && !q && !day && <CategoryTops />}
    </>
  );
}

function ViewSwitch({
  view,
  onChange,
  phone,
  inMap = false,
}: {
  view: BrowseView;
  onChange: (view: BrowseView) => void;
  phone: boolean;
  inMap?: boolean;
}) {
  const { t } = useTranslation();
  const options: BrowseView[] = phone ? ["list", "calendar", "map"] : ["list", "calendar"];
  return (
    <div className={inMap ? "lang view-switch in-map" : "lang view-switch"} role="group" aria-label={t("list.view")}>
      {options.map((value) => (
        <button key={value} type="button" aria-pressed={view === value} onClick={() => onChange(value)}>
          {value === "list" ? t("list.viewList") : value === "calendar" ? t("list.viewCalendar") : t("list.viewMap")}
        </button>
      ))}
    </div>
  );
}
