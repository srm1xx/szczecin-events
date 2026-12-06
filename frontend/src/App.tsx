import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import { CloseIcon, Mark, MenuIcon, MoonIcon, SunIcon } from "./components/icons";
import { SearchField } from "./components/SearchField";
import { type Language, LANGUAGES, setLanguage } from "./i18n";
import { useAuth } from "./lib/auth";
import { useTheme } from "./lib/theme";

const NAV_CATEGORIES = ["koncert", "teatr", "wystawa", "dzieci"] as const;

function LanguageSwitch() {
  const { t, i18n } = useTranslation();
  return (
    <div className="lang" role="group" aria-label={t("nav.language")}>
      {LANGUAGES.map((lang: Language) => (
        <button
          key={lang}
          type="button"
          lang={lang}
          aria-pressed={i18n.language === lang}
          aria-label={lang === "pl" ? "Polski" : "English"}
          onClick={() => setLanguage(lang)}
        >
          {lang.toUpperCase()}
        </button>
      ))}
    </div>
  );
}

function ThemeButton() {
  const { t } = useTranslation();
  const [theme, setTheme] = useTheme();
  const dark = theme === "dark";
  return (
    <button
      type="button"
      className="icon-btn"
      aria-label={dark ? t("nav.themeToLight") : t("nav.themeToDark")}
      title={dark ? t("nav.themeToLight") : t("nav.themeToDark")}
      onClick={() => setTheme(dark ? "light" : "dark")}
    >
      {dark ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}

function NavLinks() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const location = useLocation();
  const params = new URLSearchParams(location.search);
  return (
    <>
      {NAV_CATEGORIES.map((slug) => (
        <Link
          key={slug}
          to={`/?cat=${slug}`}
          aria-current={location.pathname === "/" && params.get("cat") === slug ? "page" : undefined}
        >
          {t(`tabs.${slug}`)}
        </Link>
      ))}
      {user && (
        <NavLink to="/?feed=1" aria-current={params.get("feed") === "1" ? "page" : undefined}>
          {t("nav.forYou")}
        </NavLink>
      )}
      <NavLink to="/assistant">{t("nav.assistant")}</NavLink>
      <NavLink to="/sources">{t("nav.sources")}</NavLink>
      {user ? (
        <NavLink to="/account">{t("nav.account")}</NavLink>
      ) : (
        <NavLink to="/login">{t("nav.login")}</NavLink>
      )}
    </>
  );
}

function SiteFooter() {
  const { t } = useTranslation();
  return (
    <footer className="site-footer">
      <div className="wrap">
        <p className="footer-name">Szczecin Events</p>
        <div className="footer-grid">
          <p>{t("footer.about")}</p>
          <nav aria-label="Szczecin Events">
            <NavLinks />
          </nav>
          <p>{t("footer.thesis")}</p>
        </div>
        <div className="footer-credits">
          <a href="https://commons.wikimedia.org/w/index.php?curid=162211656" target="_blank" rel="noreferrer">
            {t("footer.photo")}
          </a>
          <a href="https://commons.wikimedia.org/wiki/File:POL_Szczecin_COA.svg" target="_blank" rel="noreferrer">
            {t("footer.crest")}
          </a>
          <span>{t("footer.map")}</span>
        </div>
      </div>
    </footer>
  );
}

export default function App() {
  const { t } = useTranslation();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const onPhoto = location.pathname === "/";
  const [theme, setTheme] = useTheme();

  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname, location.search]);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);
  useEffect(() => {
    document.body.style.overflow = menuOpen ? "hidden" : "";
  }, [menuOpen]);

  return (
    <>
      <header className={onPhoto ? "site-header on-photo" : "site-header"}>
        <div className="wrap">
          <Link to="/" className="brand" aria-label={t("nav.home")}>
            <Mark size={30} />
            Szczecin Events
          </Link>
          <SearchField className="header-search" />
          <nav className="header-nav" aria-label="Szczecin Events">
            <NavLinks />
          </nav>
          <div className="header-tools">
            <LanguageSwitch />
            <ThemeButton />
            <button
              type="button"
              className="icon-btn menu-btn"
              aria-label={t("nav.menu")}
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(true)}
            >
              <MenuIcon />
            </button>
          </div>
        </div>
      </header>

      {menuOpen && (
        <div className="sheet" role="dialog" aria-modal="true" aria-label={t("nav.menu")}>
          <div className="sheet-top">
            <Link to="/" className="brand">
              <Mark size={30} />
              Szczecin Events
            </Link>
            <button type="button" className="icon-btn" aria-label={t("nav.close")} onClick={() => setMenuOpen(false)}>
              <CloseIcon />
            </button>
          </div>
          <nav aria-label="Szczecin Events">
            <NavLinks />
          </nav>
          <div className="setting">
            <span>{t("nav.language")}</span>
            <LanguageSwitch />
          </div>
          <div className="setting">
            <span>{t("nav.theme")}</span>
            <div className="lang" role="group" aria-label={t("nav.theme")}>
              {(["light", "dark"] as const).map((value) => (
                <button key={value} type="button" aria-pressed={theme === value} onClick={() => setTheme(value)}>
                  {t(`nav.${value}`)}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      <main>
        <Outlet />
      </main>
      <SiteFooter />
    </>
  );
}
