import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { getMeta, getSources, getStats, runSource } from "../api/client";
import { useAuth } from "../lib/auth";
import { formatStamp } from "../lib/format";

const STATUS_PILL = { success: "pill pos", failed: "pill neg", running: "pill" } as const;

export default function SourcesPage() {
  const { t, i18n } = useTranslation();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const lang = i18n.language;
  const queryClient = useQueryClient();
  const [triggered, setTriggered] = useState<Record<string, number>>({});

  const meta = useQuery({ queryKey: ["meta"], queryFn: getMeta, staleTime: Infinity });
  const stats = useQuery({ queryKey: ["stats"], queryFn: getStats, staleTime: 60_000 });
  const sources = useQuery({
    queryKey: ["sources"],
    queryFn: getSources,
    refetchInterval: (query) => {
      const anyRunning = query.state.data?.some((s) => s.last_run?.status === "running");
      const recent = Object.values(triggered).some((at) => Date.now() - at < 60_000);
      return anyRunning || recent ? 2000 : false;
    },
  });

  const run = useMutation({
    mutationFn: runSource,
    onMutate: (id) => setTriggered((prev) => ({ ...prev, [id]: Date.now() })),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["sources"] }),
  });

  const list = sources.data ?? [];
  const totalUpcoming = list.reduce((sum, s) => sum + s.upcoming_events, 0);

  const isBusy = (id: string) => {
    const source = list.find((s) => s.id === id);
    if (source?.last_run?.status === "running") return true;
    const at = triggered[id];
    if (!at) return false;
    const startedAfter = source?.last_run && new Date(source.last_run.started_at).getTime() >= at - 5000;
    return !startedAfter && Date.now() - at < 60_000;
  };

  return (
    <div className="wrap">
      <div className="page-head">
        <h1>{t("sources.title")}</h1>
        <p>
          {sources.data && meta.data
            ? t("sources.finding", { count: list.length, events: totalUpcoming, hours: meta.data.scrape_interval_hours })
            : "\u00a0"}
        </p>
      </div>

      {stats.data && (
        <dl className="facts quality">
          <div>
            <dt>{t("stats.total")}</dt>
            <dd>{stats.data.events_total}</dd>
          </div>
          <div>
            <dt>{t("stats.upcoming")}</dt>
            <dd>{stats.data.events_upcoming}</dd>
          </div>
          <div>
            <dt>{t("stats.withDescription")}</dt>
            <dd>
              {stats.data.with_description}
              <span className="sub">{pct(stats.data.with_description, stats.data.events_total)}</span>
            </dd>
          </div>
          <div>
            <dt>{t("stats.withImage")}</dt>
            <dd>
              {stats.data.with_image}
              <span className="sub">{pct(stats.data.with_image, stats.data.events_total)}</span>
            </dd>
          </div>
          <div>
            <dt>{t("stats.withPrice")}</dt>
            <dd>
              {stats.data.with_price}
              <span className="sub">{pct(stats.data.with_price, stats.data.events_total)}</span>
            </dd>
          </div>
          <div>
            <dt>{t("stats.withCoords")}</dt>
            <dd>
              {stats.data.with_coords}
              <span className="sub">{pct(stats.data.with_coords, stats.data.events_total)}</span>
            </dd>
          </div>
          <div>
            <dt>{t("stats.withEmbedding")}</dt>
            <dd>
              {stats.data.with_embedding}
              <span className="sub">{pct(stats.data.with_embedding, stats.data.events_total)}</span>
            </dd>
          </div>
        </dl>
      )}

      {sources.isError ? (
        <div className="state" role="alert">
          {t("sources.error")}
          <button type="button" className="btn ink" onClick={() => sources.refetch()}>
            {t("list.retry")}
          </button>
        </div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>{t("sources.source")}</th>
                <th className="n">{t("sources.upcoming")}</th>
                <th className="n">{t("stats.withImage")}</th>
                <th className="n">{t("stats.withDescription")}</th>
                <th>{t("sources.lastRun")}</th>
                <th>{t("sources.status")}</th>
                <th className="n">{t("sources.pages")}</th>
                <th className="n">{t("sources.newEvents")}</th>
                <th>
                  <span className="visually-hidden">{t("sources.run")}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {sources.isPending
                ? Array.from({ length: 3 }, (_, i) => (
                    <tr key={i}>
                      <td colSpan={9}>
                        <span className="skeleton" style={{ height: 24 }} />
                      </td>
                    </tr>
                  ))
                : list.map((source) => {
                    const lastRun = source.last_run;
                    const busy = isBusy(source.id);
                    const status = busy ? "running" : lastRun?.status;
                    const quality = stats.data?.sources.find((row) => row.source_id === source.id);
                    return (
                      <tr key={source.id}>
                        <td>
                          <strong>{source.name}</strong>
                          <span className="sub">
                            <a href={source.base_url} target="_blank" rel="noreferrer">
                              {source.base_url.replace(/^https?:\/\//, "")}
                            </a>
                          </span>
                        </td>
                        <td className="n" data-label={t("sources.upcoming")}>{source.upcoming_events}</td>
                        <td className="n" data-label={t("stats.withImage")}>
                          {quality ? `${quality.with_image}/${quality.events}` : "—"}
                        </td>
                        <td className="n" data-label={t("stats.withDescription")}>
                          {quality ? `${quality.with_description}/${quality.events}` : "—"}
                        </td>
                        <td data-label={t("sources.lastRun")}>
                          {lastRun ? (
                            formatStamp(lastRun.finished_at ?? lastRun.started_at, lang)
                          ) : (
                            <span className="dash">{t("sources.never")}</span>
                          )}
                          {lastRun?.error && <span className="sub err">{lastRun.error}</span>}
                        </td>
                        <td data-label={t("sources.status")}>
                          {status && <span className={STATUS_PILL[status]}>{t(`sources.statuses.${status}`)}</span>}
                        </td>
                        <td className="n" data-label={t("sources.pages")}>{lastRun?.pages_fetched ?? "—"}</td>
                        <td className="n" data-label={t("sources.newEvents")}>{lastRun?.new_events ?? "—"}</td>
                        <td className="n run-cell">
                          {isAdmin ? (
                            <button type="button" className="btn ink" disabled={busy} onClick={() => run.mutate(source.id)}>
                              {busy ? t("sources.running") : t("sources.run")}
                            </button>
                          ) : (
                            <span className="dash">{t("sources.adminOnly")}</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
            </tbody>
          </table>
        </div>
      )}
      <p className="note">{t("sources.note")}</p>
    </div>
  );
}

function pct(part: number, total: number) {
  if (!total) return "0%";
  return `${Math.round((part / total) * 100)}%`;
}
