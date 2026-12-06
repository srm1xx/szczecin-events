import { useQuery } from "@tanstack/react-query";
import { FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, Navigate } from "react-router-dom";

import { getCategories, getFeed, getSaved, updateProfile } from "../api/client";
import { EventCard } from "../components/EventRow";
import { useAuth } from "../lib/auth";

export default function AccountPage() {
  const { t, i18n } = useTranslation();
  const { user, loading, logout, refreshUser } = useAuth();
  const [name, setName] = useState("");
  const [categories, setCategories] = useState<string[]>([]);
  const [freeOnly, setFreeOnly] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const catalog = useQuery({ queryKey: ["categories"], queryFn: getCategories, staleTime: Infinity });
  const feed = useQuery({ queryKey: ["feed"], queryFn: () => getFeed(12), enabled: Boolean(user) });
  const saved = useQuery({ queryKey: ["saved"], queryFn: () => getSaved(1, 8), enabled: Boolean(user) });

  useEffect(() => {
    if (!user) return;
    setName(user.display_name ?? "");
    setCategories(user.profile?.category_slugs ?? []);
    setFreeOnly(Boolean(user.profile?.free_only));
  }, [user]);

  if (loading) return <div className="wrap state">{t("auth.loading")}</div>;
  if (!user) return <Navigate to="/login?next=/account" replace />;

  async function onSave(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      await updateProfile({
        display_name: name.trim() || undefined,
        category_slugs: categories,
        free_only: freeOnly,
        locale: i18n.language === "en" ? "en" : "pl",
      });
      await refreshUser();
      setMessage(t("account.saved"));
    } catch (err) {
      setMessage(err instanceof Error ? err.message : t("auth.error"));
    } finally {
      setBusy(false);
    }
  }

  function toggleCategory(slug: string) {
    setCategories((prev) => (prev.includes(slug) ? prev.filter((s) => s !== slug) : [...prev, slug]));
  }

  return (
    <div className="wrap">
      <div className="page-head account-head">
        <div>
          <h1>{t("account.title")}</h1>
          <p>
            {user.email}
            {user.role === "admin" ? ` · ${t("account.admin")}` : ""}
          </p>
        </div>
        <button type="button" className="btn" onClick={logout}>
          {t("auth.logout")}
        </button>
      </div>

      <form className="auth-form profile-form" onSubmit={onSave}>
        <label>
          <span>{t("auth.displayName")}</span>
          <input value={name} onChange={(e) => setName(e.target.value)} maxLength={100} />
        </label>
        <fieldset>
          <legend>{t("account.interests")}</legend>
          <div className="chip-grid">
            {(catalog.data ?? []).map((cat) => {
              const label = i18n.language === "en" ? cat.name_en : cat.name_pl;
              const on = categories.includes(cat.slug);
              return (
                <button
                  key={cat.slug}
                  type="button"
                  className={on ? "chip on" : "chip"}
                  aria-pressed={on}
                  onClick={() => toggleCategory(cat.slug)}
                >
                  {label}
                </button>
              );
            })}
          </div>
        </fieldset>
        <label className="check">
          <input type="checkbox" checked={freeOnly} onChange={(e) => setFreeOnly(e.target.checked)} />
          <span>{t("account.freeOnly")}</span>
        </label>
        {message && <p className="form-note">{message}</p>}
        <button className="btn primary" type="submit" disabled={busy}>
          {busy ? t("auth.working") : t("account.save")}
        </button>
      </form>

      <section className="more" aria-labelledby="feed-title">
        <div className="more-head">
          <h2 id="feed-title">{t("account.forYou")}</h2>
          <Link to="/?feed=1">{t("account.openFeed")}</Link>
        </div>
        {feed.isPending ? (
          <div className="state">{t("auth.loading")}</div>
        ) : (
          <div className="cards">
            {(feed.data ?? []).slice(0, 4).map((event, index) => (
              <EventCard key={event.id} event={event} index={index} onGround />
            ))}
          </div>
        )}
      </section>

      <section className="more" aria-labelledby="saved-title">
        <div className="more-head">
          <h2 id="saved-title">{t("account.savedEvents")}</h2>
          <Link to="/saved">{t("account.viewSaved")}</Link>
        </div>
        {(saved.data?.items.length ?? 0) === 0 ? (
          <p className="muted">{t("account.noSaved")}</p>
        ) : (
          <div className="cards">
            {saved.data!.items.map((event, index) => (
              <EventCard key={event.id} event={event} index={index} onGround />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
