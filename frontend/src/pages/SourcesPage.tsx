import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { getMeta, getSources, runSource } from "../api/client";
import { formatStamp } from "../lib/format";

const STATUS_PILL = { success: "pill pos", failed: "pill neg", running: "pill" } as const;

export default function SourcesPage() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const queryClient = useQueryClient();
  const [triggered, setTriggered] = useState<Record<string, number>>({});

  const meta = useQuery({ queryKey: ["meta"], queryFn: getMeta, staleTime: Infinity });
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
    <>
      <div className="title-row">
        <div>
          <h1>{t("sources.title")}</h1>
          <p className="sub">
            {sources.data && meta.data
              ? t("sources.finding", {
                  count: list.length,
                  events: totalUpcoming,
                  hours: meta.data.scrape_interval_hours,
                })
              : "\u00a0"}
          </p>
        </div>
      </div>

      <section className="panel" aria-label={t("sources.title")}>
        {sources.isError ? (
          <div className="state" role="alert">
            {t("sources.error")}
            <button type="button" className="btn" onClick={() => sources.refetch()}>
              {t("events.retry")}
            </button>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="sources-table">
              <thead>
                <tr>
                  <th>{t("sources.source")}</th>
                  <th className="n">{t("sources.upcoming")}</th>
                  <th>{t("sources.lastRun")}</th>
                  <th>{t("sources.status")}</th>
                  <th className="n">{t("sources.pages")}</th>
                  <th className="n">{t("sources.newEvents")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {sources.isPending
                  ? Array.from({ length: 3 }, (_, i) => (
                      <tr key={i}>
                        <td colSpan={7}>
                          <span className="skeleton" style={{ display: "block", height: 20 }} />
                        </td>
                      </tr>
                    ))
                  : list.map((source) => {
                      const lastRun = source.last_run;
                      const busy = isBusy(source.id);
                      return (
                        <tr key={source.id}>
                          <td className="name">
                            {source.name}
                            <span className="sub">
                              <a href={source.base_url} target="_blank" rel="noreferrer">
                                {source.base_url.replace(/^https?:\/\//, "")}
                              </a>
                            </span>
                          </td>
                          <td className="n">{source.upcoming_events}</td>
                          <td>
                            {lastRun ? (
                              formatStamp(lastRun.finished_at ?? lastRun.started_at, lang)
                            ) : (
                              <span className="dash">{t("sources.never")}</span>
                            )}
                            {lastRun?.error && <span className="sub err">{lastRun.error}</span>}
                          </td>
                          <td>
                            {lastRun && (
                              <span className={STATUS_PILL[busy ? "running" : lastRun.status]}>
                                {t(`sources.statuses.${busy ? "running" : lastRun.status}`)}
                              </span>
                            )}
                          </td>
                          <td className="n">{lastRun?.pages_fetched ?? "—"}</td>
                          <td className="n">{lastRun?.new_events ?? "—"}</td>
                          <td className="n">
                            <button
                              type="button"
                              className="btn"
                              disabled={busy}
                              onClick={() => run.mutate(source.id)}
                            >
                              {busy ? t("sources.running") : t("sources.run")}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <p className="note">{t("sources.note")}</p>
    </>
  );
}
