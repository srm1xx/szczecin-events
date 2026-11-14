import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { CalendarIcon, CloseIcon, Mark, MenuIcon, SourcesIcon } from "./components/icons";
import { setLanguage } from "./i18n";

function Brand() {
  const { t } = useTranslation();
  return (
    <div className="brand">
      <Mark />
      <div>
        <div className="brand-name">Szczecin Events</div>
        <div className="brand-scope">{t("nav.city")}</div>
      </div>
    </div>
  );
}

export default function App() {
  const { t, i18n } = useTranslation();
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  useEffect(() => setMenuOpen(false), [location.pathname]);

  return (
    <div className="app">
      <header className="topbar">
        <Brand />
        <button
          type="button"
          className="btn ghost icon-btn menu-toggle"
          aria-label={t("nav.menu")}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen(true)}
        >
          <MenuIcon />
        </button>
      </header>

      <aside className={menuOpen ? "sidebar open" : "sidebar"}>
        <button
          type="button"
          className="btn ghost icon-btn sheet-close"
          aria-label={t("nav.close")}
          onClick={() => setMenuOpen(false)}
        >
          <CloseIcon />
        </button>
        <Brand />
        <nav aria-label="Szczecin Events">
          <NavLink to="/" end className="nav-item">
            <CalendarIcon />
            {t("nav.events")}
          </NavLink>
          <NavLink to="/sources" className="nav-item">
            <SourcesIcon />
            {t("nav.sources")}
          </NavLink>
        </nav>
        <div className="bottom">
          <span className="label" id="lang-label">
            {t("nav.language")}
          </span>
          <div className="segmented" role="group" aria-labelledby="lang-label">
            {(["pl", "en"] as const).map((lang) => (
              <button key={lang} type="button" aria-pressed={i18n.language === lang} onClick={() => setLanguage(lang)}>
                {lang === "pl" ? "Polski" : "English"}
              </button>
            ))}
          </div>
        </div>
      </aside>

      <main className="canvas">
        <Outlet />
      </main>
    </div>
  );
}
