import { useTranslation } from "react-i18next";

import type { DayCount } from "../api/client";
import { formatDayLong, formatDayShort } from "../lib/format";

type Props = {
  days: DayCount[] | undefined;
  selected: string | null;
  onSelect: (day: string | null) => void;
  loading: boolean;
};

/** The next fourteen days in Szczecin as a column per day; the column is also the day filter. */
export function DayStrip({ days, selected, onSelect, loading }: Props) {
  const { t, i18n } = useTranslation();
  const max = Math.max(1, ...(days ?? []).map((d) => d.count));
  const highlighted = selected ?? days?.[0]?.date;

  return (
    <section className="panel day-strip" aria-labelledby="days-heading">
      <header>
        <h2 id="days-heading">{t("events.days")}</h2>
        {selected && (
          <button type="button" className="card-link" onClick={() => onSelect(null)}>
            {t("events.allDays")}
          </button>
        )}
      </header>
      <div className="days" role="group" aria-label={t("events.days")}>
        {loading || !days
          ? Array.from({ length: 14 }, (_, i) => (
              <span key={i} className="day">
                <span className="skeleton" style={{ height: 14, width: 28 }} />
                <span className="bar-lane" />
                <span className="skeleton" style={{ height: 14, width: 20 }} />
              </span>
            ))
          : days.map((d, index) => {
              const short = formatDayShort(d.date, i18n.language);
              const isHighlighted = d.date === highlighted;
              return (
                <button
                  key={d.date}
                  type="button"
                  className={`day${isHighlighted ? " is-highlighted" : ""}`}
                  aria-pressed={d.date === selected}
                  aria-label={`${formatDayLong(d.date, i18n.language)}: ${t("events.dayCount", { count: d.count })}`}
                  onClick={() => onSelect(d.date === selected ? null : d.date)}
                >
                  <span className="day-name">{index === 0 ? t("events.today") : short.weekday}</span>
                  <span className="day-date num">
                    {short.day} {short.month}
                  </span>
                  <span className="bar-lane">
                    {d.count > 0 && <span className="bar" style={{ height: `${(d.count / max) * 100}%` }} />}
                  </span>
                  <span className="day-count num">{d.count}</span>
                </button>
              );
            })}
      </div>
    </section>
  );
}
