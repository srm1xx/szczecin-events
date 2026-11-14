import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { type EventFilters, getCategories, getDayCounts, getEvents, getSources } from "../api/client";
import { DayStrip } from "../components/DayStrip";
import { EventRow } from "../components/EventRow";
import { CloseIcon, SearchIcon } from "../components/icons";
import { categoryName, dayBounds, formatDayLong, formatStamp, localDate, todayLocal } from "../lib/format";

const PAGE_SIZE = 50;

function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return debounced;
}

const capitalise = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export default function EventsPage() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const [params, setParams] = useSearchParams();

  const day = params.get("day");
  const venueId = params.get("venue") ?? undefined;
  const filters: EventFilters = useMemo(
    () => ({ q: params.get("q") ?? "", category: params.getAll("cat"), free: params.get("free") === "1", venueId }),
    [params, venueId],
  );

  const [search, setSearch] = useState(filters.q ?? "");
  const debouncedSearch = useDebounced(search, 300);
  useEffect(() => {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (debouncedSearch.trim()) next.set("q", debouncedSearch);
        else next.delete("q");
        return next;
      },
      { replace: true },
    );
  }, [debouncedSearch, setParams]);

  const update = (change: (next: URLSearchParams) => void) =>
    setParams((prev) => {
      const next = new URLSearchParams(prev);
      change(next);
      return next;
    });

  const toggleCategory = (slug: string) =>
    update((next) => {
      const selected = next.getAll("cat");
      next.delete("cat");
      const updated = selected.includes(slug) ? selected.filter((s) => s !== slug) : [...selected, slug];
      updated.forEach((s) => next.append("cat", s));
    });

  const clearFilters = () => {
    setSearch("");
    setParams(new URLSearchParams());
  };

  const filterKey = [filters.q, filters.category, filters.free, filters.venueId];
  const range = day ? dayBounds(day) : {};

  const categories = useQuery({ queryKey: ["categories"], queryFn: getCategories, staleTime: Infinity });
  const sources = useQuery({ queryKey: ["sources"], queryFn: getSources });
  const overview = useQuery({ queryKey: ["days", "all"], queryFn: () => getDayCounts({}) });
  const upcoming = useQuery({ queryKey: ["events", "total"], queryFn: () => getEvents({}, {}, 1, 1) });
  const days = useQuery({
    queryKey: ["days", ...filterKey],
    queryFn: () => getDayCounts(filters),
    placeholderData: keepPreviousData,
  });
  const list = useInfiniteQuery({
    queryKey: ["events", ...filterKey, day],
    queryFn: ({ pageParam }) => getEvents(filters, range, pageParam, PAGE_SIZE),
    initialPageParam: 1,
    getNextPageParam: (last) => (last.page * last.page_size < last.total ? last.page + 1 : undefined),
    placeholderData: keepPreviousData,
  });

  const events = list.data?.pages.flatMap((page) => page.items) ?? [];
  const total = list.data?.pages[0]?.total ?? 0;
  const today = todayLocal();
  const floor = day ?? today;

  const groups = useMemo(() => {
    const byDay = new Map<string, typeof events>();
    for (const event of events) {
      const start = localDate(event.starts_at);
      const key = start < floor ? floor : start;
      byDay.set(key, [...(byDay.get(key) ?? []), event]);
    }
    return [...byDay.entries()];
  }, [events, floor]);

  const lastCollected = sources.data
    ?.map((s) => s.last_run?.finished_at)
    .filter((v): v is string => Boolean(v))
    .sort()
    .at(-1);
  const venueName = venueId ? events.find((e) => e.venue?.id === venueId)?.venue?.name : null;
  const hasFilters = Boolean(filters.q || filters.category?.length || filters.free || venueId || day);

  return (
    <>
      <div className="title-row">
        <div>
          <h1>{t("events.title")}</h1>
          <p className="sub">
            {overview.data && upcoming.data
              ? upcoming.data.total
                ? t("events.finding", {
                    today: overview.data[0]?.count ?? 0,
                    total: upcoming.data.total,
                    sources: sources.data?.filter((s) => s.active).length ?? "…",
                  })
                : t("events.findingEmpty")
              : "\u00a0"}
          </p>
        </div>
        {lastCollected && <span className="stamp">{t("events.updated", { time: formatStamp(lastCollected, lang) })}</span>}
      </div>

      <DayStrip
        days={days.data}
        selected={day}
        loading={days.isPending}
        onSelect={(value) =>
          update((next) => {
            if (value) next.set("day", value);
            else next.delete("day");
          })
        }
      />

      <section className="panel agenda" aria-label={t("nav.events")}>
        <div className="toolbar">
          <div className="toolbar-row">
            <label className="search">
              <SearchIcon />
              <input
                className="input"
                type="search"
                value={search}
                placeholder={t("events.search")}
                aria-label={t("events.searchLabel")}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            <label className="toggle">
              <input
                type="checkbox"
                className="switch"
                checked={filters.free}
                onChange={(e) =>
                  update((next) => {
                    if (e.target.checked) next.set("free", "1");
                    else next.delete("free");
                  })
                }
              />
              {t("events.freeOnly")}
            </label>
            {venueId && (
              <span className="filter-note">
                {t("events.venueFilter", { name: venueName ?? "…" })}
                <button
                  type="button"
                  className="btn ghost icon-btn"
                  aria-label={t("events.clear")}
                  onClick={() => update((next) => next.delete("venue"))}
                >
                  <CloseIcon />
                </button>
              </span>
            )}
            <span className="count num">
              {list.data ? t("events.range", { shown: events.length, total }) : ""}
            </span>
          </div>
          <div className="chips" role="group" aria-label={t("event.category")}>
            <button
              type="button"
              className="chip"
              aria-pressed={!filters.category?.length}
              onClick={() => update((next) => next.delete("cat"))}
            >
              {t("events.allCategories")}
            </button>
            {categories.data?.map((category) => (
              <button
                key={category.slug}
                type="button"
                className="chip"
                aria-pressed={filters.category?.includes(category.slug)}
                onClick={() => toggleCategory(category.slug)}
              >
                {categoryName(category, lang)}
              </button>
            ))}
          </div>
        </div>

        {list.isPending ? (
          <div aria-busy="true">
            {Array.from({ length: 6 }, (_, i) => (
              <div key={i} className="skeleton-row">
                <span className="skeleton" style={{ height: 16, width: 40 }} />
                <span className="skeleton" style={{ height: 56, width: 56 }} />
                <span style={{ display: "grid", gap: 6 }}>
                  <span className="skeleton" style={{ height: 16, width: "60%" }} />
                  <span className="skeleton" style={{ height: 12, width: "35%" }} />
                </span>
                <span className="skeleton" style={{ height: 16, width: 48 }} />
              </div>
            ))}
          </div>
        ) : list.isError ? (
          <div className="state" role="alert">
            {t("events.error")}
            <button type="button" className="btn" onClick={() => list.refetch()}>
              {t("events.retry")}
            </button>
          </div>
        ) : events.length === 0 ? (
          <div className="state">
            {t("events.empty")}
            {hasFilters && (
              <button type="button" className="btn" onClick={clearFilters}>
                {t("events.clear")}
              </button>
            )}
          </div>
        ) : (
          <>
            {groups.map(([groupDay, items]) => (
              <section key={groupDay} className="agenda-day" aria-label={formatDayLong(groupDay, lang)}>
                <h2>
                  {groupDay === today ? (
                    <>
                      {t("events.today")} <span className="muted">· {formatDayLong(groupDay, lang)}</span>
                    </>
                  ) : (
                    capitalise(formatDayLong(groupDay, lang))
                  )}
                </h2>
                {items.map((event) => (
                  <EventRow key={event.id} event={event} day={groupDay} />
                ))}
              </section>
            ))}
            {list.hasNextPage && (
              <div className="list-foot">
                <span className="num">{t("events.range", { shown: events.length, total })}</span>
                <button
                  type="button"
                  className="btn"
                  disabled={list.isFetchingNextPage}
                  onClick={() => list.fetchNextPage()}
                >
                  {t("events.more")}
                </button>
              </div>
            )}
          </>
        )}
      </section>
    </>
  );
}
