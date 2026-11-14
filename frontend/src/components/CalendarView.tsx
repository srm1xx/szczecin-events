import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import type { DayCount } from "../api/client";
import { addDays, todayLocal } from "../lib/format";

const WEEKDAYS_PL = ["pn", "wt", "śr", "cz", "pt", "so", "nd"];
const WEEKDAYS_EN = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];

function monthLength(yearMonth: string): number {
  const [year, month] = yearMonth.split("-").map(Number);
  return new Date(Date.UTC(year, month, 0)).getUTCDate();
}

/** Month grid of event counts; clicking a day filters the list to that date. */
export function CalendarView({
  days,
  selected,
  onSelect,
}: {
  days: DayCount[];
  selected: string | null;
  onSelect: (day: string | null) => void;
}) {
  const { t, i18n } = useTranslation();
  const today = todayLocal();
  const byDate = useMemo(() => new Map(days.map((d) => [d.date, d.count])), [days]);
  const labels = i18n.language === "en" ? WEEKDAYS_EN : WEEKDAYS_PL;
  const monthStart = `${today.slice(0, 7)}-01`;
  const firstWeekday = (new Date(`${monthStart}T12:00:00Z`).getUTCDay() + 6) % 7;
  const length = monthLength(monthStart.slice(0, 7));

  const cells = useMemo(() => {
    const out: { date: string | null; count: number }[] = [];
    for (let i = 0; i < firstWeekday; i++) out.push({ date: null, count: 0 });
    for (let day = 0; day < length; day++) {
      const date = addDays(monthStart, day);
      out.push({ date, count: byDate.get(date) ?? 0 });
    }
    while (out.length % 7 !== 0) out.push({ date: null, count: 0 });
    return out;
  }, [byDate, firstWeekday, length, monthStart]);

  const title = new Intl.DateTimeFormat(i18n.language === "en" ? "en-GB" : "pl-PL", {
    month: "long",
    year: "numeric",
    timeZone: "Europe/Warsaw",
  }).format(new Date(`${monthStart}T12:00:00Z`));

  return (
    <div className="cal" aria-label={t("list.viewCalendar")}>
      <div className="cal-head">
        <h3>{title}</h3>
        {selected && (
          <button type="button" className="text-btn" onClick={() => onSelect(null)}>
            {t("filters.anytime")}
          </button>
        )}
      </div>
      <div className="cal-weekdays" aria-hidden="true">
        {labels.map((label) => (
          <span key={label}>{label}</span>
        ))}
      </div>
      <div className="cal-grid" role="grid">
        {cells.map((cell, index) => {
          if (!cell.date) return <span key={`e-${index}`} className="cal-cell empty" />;
          const past = cell.date < today;
          const isToday = cell.date === today;
          const active = cell.date === selected;
          return (
            <button
              key={cell.date}
              type="button"
              className="cal-cell"
              role="gridcell"
              disabled={past && !isToday}
              aria-pressed={active}
              aria-label={`${cell.date}: ${t("list.count", { count: cell.count })}`}
              data-today={isToday || undefined}
              data-busy={cell.count > 0 || undefined}
              onClick={() => onSelect(active ? null : cell.date)}
            >
              <span className="cal-day num">{Number(cell.date.slice(8))}</span>
              {cell.count > 0 && <span className="cal-count num">{cell.count}</span>}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export function dayFromParams(params: URLSearchParams): string | null {
  const day = params.get("day");
  return day && /^\d{4}-\d{2}-\d{2}$/.test(day) ? day : null;
}
