import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { getHealth } from "./api/client";
import { LANGUAGES } from "./i18n";

export default function App() {
  const { t, i18n } = useTranslation();
  const health = useQuery({ queryKey: ["health"], queryFn: getHealth, retry: false });

  const statusKey = health.isError ? "offline" : (health.data?.status ?? "offline");

  return (
    <div className="app">
      <header className="header">
        <span className="brand">Szczecin Events</span>
        <nav className="lang-switch" aria-label="Language">
          {LANGUAGES.map((lng) => (
            <button
              key={lng}
              type="button"
              aria-pressed={i18n.resolvedLanguage === lng}
              onClick={() => i18n.changeLanguage(lng)}
            >
              {lng.toUpperCase()}
            </button>
          ))}
        </nav>
      </header>

      <main className="main">
        <h1>{t("tagline")}</h1>
        <p className="muted">{t("feed.empty")}</p>
      </main>

      <footer className="footer">
        {t("status.label")}: {health.isPending ? "…" : t(`status.${statusKey}`)}
        {health.data?.pgvector && ` · pgvector ${health.data.pgvector}`}
      </footer>
    </div>
  );
}
